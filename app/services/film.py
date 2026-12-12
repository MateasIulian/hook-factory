"""Etapa film: planurile unui storyboard aprobat devin video (image-to-video), apoi montajul final pe beat.

Fiecare plan: imaginea lui din storyboard e primul cadru, `miscare` (tradusă în engleză, cu limbaj de cameră)
e promptul video. Video-urile se generează în paralel (până la `imagini_in_paralel`), iar montajul
taie din ele pe beat, cu momentele calculate în `clip.momente_in_plan`.
"""

import json
import logging
import math
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.baza import SchemaStricta
from app.models.idei import IdeeSalvata
from app.models.job import Job
from app.services import magnific, stocare
from app.services.claude import cere_structurat
from app.services.clip import momente_in_plan, monteaza_idee
from app.services.generare import (
    EroareGenerare,
    Raporteaza,
    Sarcina,
    ruleaza_in_paralel,
)
from app.services.montaj import durata_tranzitie
from app.services.presete import preset_pentru
from app.services.prompturi_imagini import (
    SISTEM_VIDEO,
    cerere_prompturi_video,
    plan_moment_cheie,
)

log = logging.getLogger(__name__)


class PrompturiVideo(SchemaStricta):
    prompturi: list[str]


@dataclass(frozen=True)
class ModelVideo:
    slug: str
    rezolutie: str
    durate: tuple[int, ...]  # duratele permise de model, în secunde
    cost_pe_secunda: int  # simulate_cost 12.12, 9:16, fără sunet
    cu_referinta: bool = False


MODELE_VIDEO: dict[str, ModelVideo] = {
    "veo-3.1": ModelVideo("google-veo3_1", "720p", (4, 6, 8), 200),
    "seedance-2.0": ModelVideo("bytedance-seedance-pro-2.0", "720p", tuple(range(4, 16)), 280),
    "seedance-2.5": ModelVideo("bytedance-seedance-pro-2.5", "720p", tuple(range(4, 31)), 440),
}

# Cuvintele din `miscare` care arată o mișcare de cameră spectaculoasă (merită modelul mai scump).
MISCARI_SPECTACULOASE = ("arc", "circular", "în jurul", "ocolește", "orbit", "rotește", "macara", "dronă",
                         "urmărește", "lateral", "travelling")


def necesar_planuri(salvata: IdeeSalvata) -> dict[int, float]:
    """Cât video cere fiecare plan: momentul tăieturii în plan + lungimea ei + tranziția (cea mai lungă)."""
    tranzitie = durata_tranzitie(preset_pentru(salvata.format))
    cadre = salvata.idee.cadre
    necesar: dict[int, float] = {}
    for cadru, moment in zip(cadre, momente_in_plan(cadre), strict=True):
        necesar[cadru.plan] = max(necesar.get(cadru.plan, 0.0), moment + (cadru.pana_la - cadru.de_la) + tranzitie)
    return {n: necesar.get(n, 0.0) for n in range(1, len(salvata.idee.planuri) + 1)}


def durata_pentru(model: ModelVideo, necesar: float) -> int:
    """Cea mai scurtă durată permisă care acoperă planul (cel puțin `durata_video_s`); altfel, cea mai lungă."""
    minim = max(setari().durata_video_s, math.ceil(necesar - 0.05))
    return min((d for d in model.durate if d >= minim), default=max(model.durate))


def modele_planuri(salvata: IdeeSalvata) -> dict[int, ModelVideo]:
    """Modelul fiecărui plan: Seedance pe momentul-cheie, pe cel mult `planuri_spectaculoase_max` planuri
    cu mișcare de cameră spectaculoasă și pe planurile prea lungi pentru Veo; Veo 3.1 pe restul."""
    s = setari()
    natural, spectaculos = MODELE_VIDEO[s.model_video_natural], MODELE_VIDEO[s.model_video_cheie]
    planuri = salvata.idee.planuri
    cheie = plan_moment_cheie(salvata)
    scoruri = {
        n: sum(cuvant in p.miscare.casefold() for cuvant in MISCARI_SPECTACULOASE)
        for n, p in enumerate(planuri, 1)
        if n != cheie
    }
    alese = sorted((n for n, scor in scoruri.items() if scor > 0), key=lambda n: -scoruri[n])
    # planurile mai lungi decât permite modelul natural merg tot pe Seedance (altfel s-ar îngheța imaginea)
    prea_lungi = {n for n, necesar in necesar_planuri(salvata).items() if math.ceil(necesar - 0.05) > max(natural.durate)}
    seedance = {cheie, *alese[: s.planuri_spectaculoase_max], *prea_lungi} - {None}
    return {n: spectaculos if n in seedance else natural for n in range(1, len(planuri) + 1)}


def durate_video(salvata: IdeeSalvata) -> dict[int, int]:
    """Durata video-ului fiecărui plan, pe duratele permise de modelul lui (altfel montajul ar îngheța cadrul)."""
    modele = modele_planuri(salvata)
    return {n: durata_pentru(modele[n], necesar) for n, necesar in necesar_planuri(salvata).items()}


def estimeaza_credite_film(salvata: IdeeSalvata) -> int:
    modele = modele_planuri(salvata)
    return sum(durata * modele[n].cost_pe_secunda for n, durata in durate_video(salvata).items())


def parametri_plan(salvata: IdeeSalvata, n: int, prompt: str, start: str) -> dict:
    model = modele_planuri(salvata)[n]
    return magnific.parametri_video(model.slug, prompt, start, durate_video(salvata)[n], model.rezolutie, model.cu_referinta)


def simuleaza_film(salvata: IdeeSalvata, storyboard: Job, prompturi: list[str]) -> dict[int, tuple[str, int, int]]:
    """Plan → (modelul, durata, costul exact cu simulate_cost, gratuit), înainte de generare."""
    imagini = recupereaza_ids_planuri(storyboard)
    rezultat = {}
    for n in range(1, len(salvata.idee.planuri) + 1):
        parametri = parametri_plan(salvata, n, prompturi[n - 1], imagini[n])
        simulare = magnific.simuleaza_cost_video(parametri)
        if simulare.eroare:
            raise EroareGenerare(f"Simularea planului {n} a fost respinsă: {simulare.eroare}")
        rezultat[n] = (parametri["slug"], parametri["duration"], simulare.credite)
    return rezultat


def prompturi_video(salvata: IdeeSalvata) -> list[str]:
    """Promptul video al fiecărui plan, în engleză; dacă Claude greșește numărul, rămâne `miscare`."""
    planuri = salvata.idee.planuri
    raspuns = cere_structurat(SISTEM_VIDEO, cerere_prompturi_video(salvata), PrompturiVideo)
    if len(raspuns.prompturi) != len(planuri):
        log.warning("Prompturi video: %d pentru %d planuri; folosesc `miscare`.", len(raspuns.prompturi), len(planuri))
        return [p.miscare for p in planuri]
    return raspuns.prompturi


FISIER_PROMPTURI = "prompturi_video.json"


def prompturi_aprobate(storyboard: Job, numar: int) -> list[str] | None:
    """Prompturile video revizuite de om, salvate lângă storyboard (au prioritate față de cele generate)."""
    cale = setari().dir_output / storyboard.job / FISIER_PROMPTURI
    if not cale.is_file():
        return None
    prompturi = json.loads(cale.read_text("utf-8"))
    if len(prompturi) != numar:
        log.warning("%s: %d prompturi aprobate pentru %d planuri; le ignor.", cale, len(prompturi), numar)
        return None
    log.info("Folosesc prompturile video aprobate din %s", cale)
    return prompturi


def recupereaza_ids_planuri(job: Job) -> dict[int, str]:
    """Plan → creația imaginii lui. Joburile vechi (fără planuri_ids) se potrivesc după „Scene: <descriere>”."""
    if job.planuri_ids:
        return dict(job.planuri_ids)
    planuri = stocare.citeste_idee(job.idee_id).idee.planuri
    creatii = magnific.prompturi_creatii(job.identificatori)
    ids = {}
    for numar, plan in enumerate(planuri, start=1):
        if gasite := [c.identifier for c in creatii if f"Scene: {plan.descriere}" in c.prompt]:
            ids[numar] = gasite[0]
    log.info("%s: ID-uri recuperate pentru planurile %s", job.job, sorted(ids))
    return ids


def genereaza_film(
    salvata: IdeeSalvata,
    storyboard: Job,
    folder: Path,
    raporteaza: Raporteaza,
    identificatori: list[str],
    ids_video: dict[int, str],
) -> Path:
    """Toate planurile devin video în paralel, apoi montajul final. Întoarce clipul."""
    folder.mkdir(parents=True, exist_ok=True)
    planuri = salvata.idee.planuri

    raporteaza(2, "verific creditele")
    necesar = estimeaza_credite_film(salvata)
    if (sold := magnific.sold_credite()) < necesar:
        raise EroareGenerare(f"Credite insuficiente: {sold} disponibile, {necesar} necesare.")
    imagini = recupereaza_ids_planuri(storyboard)
    if lipsa := [n for n in range(1, len(planuri) + 1) if n not in imagini]:
        raise EroareGenerare(f"Storyboard-ul {storyboard.job} nu are imaginile planurilor {lipsa}.")

    raporteaza(5, "scriu prompturile video")
    prompturi = prompturi_aprobate(storyboard, len(planuri)) or prompturi_video(salvata)

    s = setari()
    sarcini: dict[int, Sarcina] = {
        n: partial(magnific.genereaza_video, parametri_plan(salvata, n, prompturi[n - 1], imagini[n]), folder / f"video_{n:02d}")
        for n in range(1, len(planuri) + 1)
    }
    videouri = ruleaza_in_paralel(
        sarcini, s.imagini_in_paralel, raporteaza, "generez planurile video", identificatori, ids_video, (10, 85)
    )

    raporteaza(88, "montaj")
    return monteaza_idee(salvata, [videouri[n] for n in range(1, len(planuri) + 1)], folder / "clip.mp4")


def reia_film(job_id: str, prompturi_noi: dict[int, str] | None = None) -> Path:
    """Reia un film eșuat: generează doar planurile fără video (opțional cu prompturi noi), apoi montajul.

    Video-urile deja reușite (și plătite) se păstrează."""
    from app.services import joburi  # import local: joburi importă film

    job = joburi.citeste(job_id)
    storyboard = joburi.citeste(job.storyboard_job or "")
    salvata = stocare.citeste_idee(job.idee_id)
    folder = joburi.dir_job(job_id)
    numar = len(salvata.idee.planuri)
    lipsa = [n for n in range(1, numar + 1) if not (folder / f"video_{n:02d}.mp4").is_file()]
    prompturi = prompturi_aprobate(storyboard, numar) or prompturi_video(salvata)
    for n, prompt in (prompturi_noi or {}).items():
        prompturi[n - 1] = prompt

    s = setari()
    imagini = recupereaza_ids_planuri(storyboard)
    identificatori: list[str] = []
    ids = dict(job.planuri_ids)

    def raporteaza(progres: int, etapa: str) -> None:
        joburi.actualizeaza(job_id, stare="in_lucru", progres=progres, etapa=etapa, eroare=None)

    sarcini: dict[int, Sarcina] = {
        n: partial(magnific.genereaza_video, parametri_plan(salvata, n, prompturi[n - 1], imagini[n]), folder / f"video_{n:02d}")
        for n in lipsa
    }
    log.info("%s: reiau planurile %s", job_id, lipsa)
    ruleaza_in_paralel(sarcini, s.imagini_in_paralel, raporteaza, "generez planurile video", identificatori, ids, (10, 85))

    raporteaza(88, "montaj")
    videouri = [folder / f"video_{n:02d}.mp4" for n in range(1, numar + 1)]
    clip = monteaza_idee(salvata, videouri, folder / "clip.mp4")
    joburi.actualizeaza(
        job_id, stare="gata", progres=100, etapa="gata", video=joburi.url_output(job_id, clip),
        identificatori=[*job.identificatori, *identificatori], planuri_ids=ids,
    )
    return clip
