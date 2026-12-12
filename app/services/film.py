"""Etapa film: planurile unui storyboard aprobat devin video (image-to-video), apoi montajul final pe beat.

Fiecare plan: imaginea lui din storyboard e primul cadru, `miscare` (tradusă în engleză, cu limbaj de cameră)
e promptul video. Video-urile se generează în paralel (până la `imagini_in_paralel`), iar montajul
taie din ele pe beat, cu momentele calculate în `clip.momente_in_plan`.
"""

import json
import logging
import math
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
from app.services.prompturi_imagini import SISTEM_VIDEO, cerere_prompturi_video

log = logging.getLogger(__name__)


class PrompturiVideo(SchemaStricta):
    prompturi: list[str]


def durate_video(salvata: IdeeSalvata) -> dict[int, int]:
    """Durata video-ului fiecărui plan: cât cer tăieturile lui (momentul din plan + lungimea + tranziția),
    rotunjit în sus, între `durata_video_s` și `durata_video_max_s`. Altfel, montajul ar îngheța ultimul cadru."""
    s = setari()
    tranzitie = durata_tranzitie(preset_pentru(salvata.format))
    cadre = salvata.idee.cadre
    necesar: dict[int, float] = {}
    for cadru, moment in zip(cadre, momente_in_plan(cadre), strict=True):
        cat = moment + (cadru.pana_la - cadru.de_la) + tranzitie
        necesar[cadru.plan] = max(necesar.get(cadru.plan, 0.0), cat)
    return {
        n: min(max(s.durata_video_s, math.ceil(necesar.get(n, 0.0) - 0.05)), s.durata_video_max_s)
        for n in range(1, len(salvata.idee.planuri) + 1)
    }


def estimeaza_credite_film(salvata: IdeeSalvata) -> int:
    """Estimare proporțională cu secundele de video (costul de referință e pentru `durata_video_s`)."""
    s = setari()
    return round(sum(durate_video(salvata).values()) * s.cost_credite_video / s.durata_video_s)


def simuleaza_film(salvata: IdeeSalvata, storyboard: Job, prompturi: list[str]) -> dict[int, int]:
    """Costul exact al fiecărui video, cu simulate_cost (gratuit), înainte de generare."""
    s = setari()
    imagini = recupereaza_ids_planuri(storyboard)
    costuri = {}
    for n, durata in durate_video(salvata).items():
        parametri = magnific.parametri_video(
            s.model_video, prompturi[n - 1], imagini[n], durata, s.rezolutie_video, s.video_cu_referinta
        )
        rezultat = magnific.simuleaza_cost_video(parametri)
        if rezultat.eroare:
            raise EroareGenerare(f"Simularea planului {n} a fost respinsă: {rezultat.eroare}")
        costuri[n] = rezultat.credite
    return costuri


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
    durate = durate_video(salvata)
    sarcini: dict[int, Sarcina] = {
        n: partial(
            magnific.genereaza_video,
            magnific.parametri_video(
                s.model_video, prompturi[n - 1], imagini[n], durate[n], s.rezolutie_video, s.video_cu_referinta
            ),
            folder / f"video_{n:02d}",
        )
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
    durate = durate_video(salvata)
    identificatori: list[str] = []
    ids = dict(job.planuri_ids)

    def raporteaza(progres: int, etapa: str) -> None:
        joburi.actualizeaza(job_id, stare="in_lucru", progres=progres, etapa=etapa, eroare=None)

    sarcini: dict[int, Sarcina] = {
        n: partial(
            magnific.genereaza_video,
            magnific.parametri_video(s.model_video, prompturi[n - 1], imagini[n], durate[n], s.rezolutie_video, s.video_cu_referinta),
            folder / f"video_{n:02d}",
        )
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
