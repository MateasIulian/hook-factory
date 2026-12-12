"""Etapa film: planurile unui storyboard aprobat devin video (image-to-video), apoi montajul final pe beat.

Fiecare plan: imaginea lui din storyboard e primul cadru, `miscare` (tradusă în engleză, cu limbaj de cameră)
e promptul video. Video-urile se generează în paralel (până la `imagini_in_paralel`), iar montajul
taie din ele pe beat momentele cu mișcare (`clip.momente_in_plan`).
"""

import json
import logging
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.baza import SchemaStricta
from app.models.control import RaportControl
from app.models.idei import IdeeSalvata
from app.models.job import Job
from app.models.montaj import PistaAmbianta
from app.services import magnific, stocare
from app.services.claude import cere_structurat
from app.services.clip import lungimi_pe_plan, monteaza_idee, pozitii_text_automat
from app.services.control_calitate import controleaza, controleaza_cadru
from app.services.generare import (
    EroareGenerare,
    Raporteaza,
    Sarcina,
    ruleaza_in_paralel,
)
from app.services.idei import reaplica_reguli
from app.services.miscare_video import durata_video
from app.services.prompturi_imagini import (
    SISTEM_VIDEO,
    SISTEM_VIDEO_UGC,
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
    # 1080p (simulate_cost 12.12): Veo costă la fel ca la 720p; Seedance 2.5 = 3.950 / 5 s, 2.0 = 3.500 / 5 s
    "veo-3.1-1080p": ModelVideo("google-veo3_1", "1080p", (4, 6, 8), 200),
    "seedance-2.5-1080p": ModelVideo("bytedance-seedance-pro-2.5", "1080p", tuple(range(4, 31)), 790),
    "seedance-2.0-1080p": ModelVideo("bytedance-seedance-pro-2.0", "1080p", tuple(range(4, 16)), 700, cu_referinta=True),
}

# Cuvintele din `miscare` care arată o mișcare de cameră spectaculoasă (merită modelul mai scump).
MISCARI_SPECTACULOASE = ("arc", "circular", "în jurul", "ocolește", "orbit", "rotește", "macara", "dronă",
                         "urmărește", "lateral", "travelling")


def necesar_planuri(salvata: IdeeSalvata) -> dict[int, float]:
    """Cât video cere fiecare plan: tăieturile lui, una după alta (același moment nu se repetă)."""
    lungimi = lungimi_pe_plan(salvata.idee.cadre)
    return {n: sum(lungimi.get(n, [])) for n in range(1, len(salvata.idee.planuri) + 1)}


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
    if salvata.format == "ugc":  # clip de telefon: un singur model natural (Veo 3.1, 720p), fără efecte
        return {n: natural for n in range(1, len(planuri) + 1)} | {
            n: MODELE_VIDEO[nume] for n, nume in salvata.regie.modele_video.items() if n <= len(planuri)
        }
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
    automate = {n: spectaculos if n in seedance else natural for n in range(1, len(planuri) + 1)}
    alese_de_regie = {n: MODELE_VIDEO[nume] for n, nume in salvata.regie.modele_video.items() if n in automate}
    return automate | alese_de_regie


def durate_video(salvata: IdeeSalvata) -> dict[int, int]:
    """Durata video-ului fiecărui plan, pe duratele permise de modelul lui (altfel montajul ar îngheța cadrul)."""
    modele = modele_planuri(salvata)
    return {n: durata_pentru(modele[n], necesar) for n, necesar in necesar_planuri(salvata).items()}


COST_SFX_PE_SECUNDA = 5  # audio_sfx_generate (simulate_cost 12.12: 50 de credite pe 10 s)


def estimeaza_credite_film(salvata: IdeeSalvata) -> int:
    modele = modele_planuri(salvata)
    video = sum(durata * modele[n].cost_pe_secunda for n, durata in durate_video(salvata).items())
    return video + sum(sunet.durata for sunet in salvata.regie.sunete) * COST_SFX_PE_SECUNDA


def parametri_plan(salvata: IdeeSalvata, n: int, prompt: str, start: str) -> dict:
    """Parametrii video ai planului `n`. La Seedance, cu personajul după ghid, intră ca referințe și
    fotografia personajului și foaia lui (ghidul Magnific „Making it move”)."""
    model = modele_planuri(salvata)[n]
    referinte = referinte_personaj(salvata) if model.slug.startswith("bytedance-seedance") else []
    return magnific.parametri_video(
        model.slug, prompt, start, durate_video(salvata)[n], model.rezolutie, model.cu_referinta, referinte
    )


def referinte_personaj(salvata: IdeeSalvata) -> list[str]:
    """[fotografia, foaia] personajului făcut după ghid, ca URL-uri de creație; [] altfel."""
    if not salvata.regie.personaj_ghid:
        return []
    gasite = [stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id, tip) for tip in ("personaj", "sheet")]
    return [f"creation:{g[0]}" for g in gasite if g]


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
    cu_referinte = frozenset(
        n for n, model in modele_planuri(salvata).items()
        if salvata.regie.personaj_ghid and model.slug.startswith("bytedance-seedance")
    )
    sistem = SISTEM_VIDEO_UGC if salvata.format == "ugc" else SISTEM_VIDEO
    raspuns = cere_structurat(sistem, cerere_prompturi_video(salvata, cu_referinte), PrompturiVideo)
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
    salveaza_prompturi(folder, prompturi)

    s = setari()
    sarcini: dict[int, Sarcina] = {
        n: partial(magnific.genereaza_video, parametri_plan(salvata, n, prompturi[n - 1], imagini[n]), folder / f"video_{n:02d}")
        for n in range(1, len(planuri) + 1)
    }
    ruleaza_in_paralel(
        sarcini, s.imagini_in_paralel, raporteaza, "generez planurile video", identificatori, ids_video, (10, 85)
    )

    raporteaza(88, "montaj")
    return monteaza_film(salvata, folder)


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
    prompturi = prompturi_folosite(folder, storyboard, numar) or prompturi_video(salvata)
    for n, prompt in (prompturi_noi or {}).items():
        prompturi[n - 1] = prompt
    salveaza_prompturi(folder, prompturi)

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
    clip = monteaza_film(salvata, folder)
    joburi.actualizeaza(
        job_id, stare="gata", progres=100, etapa="gata", video=joburi.url_output(job_id, clip),
        identificatori=[*job.identificatori, *identificatori], planuri_ids=ids,
    )
    return clip


def surse_film(folder: Path, numar: int) -> list[Path]:
    return [folder / f"video_{n:02d}.mp4" for n in range(1, numar + 1)]


def remonteaza(job_id: str) -> Path:
    """Reface montajul unui film din video-urile lui, după regulile actuale de tăiere (fără credite).

    Ideea se actualizează (tăieturi, texte, versuri); varianta veche rămâne în folderul jobului,
    ca `idee_inainte_reguli.json`, iar clipul vechi ca `clip_v1.mp4`."""
    from app.services import joburi  # import local: joburi importă film

    job = joburi.citeste(job_id)
    salvata = stocare.citeste_idee(job.idee_id)
    folder = joburi.dir_job(job_id)
    surse = surse_film(folder, len(salvata.idee.planuri))
    if lipsa := [s.name for s in surse if not s.is_file()]:
        raise EroareGenerare(f"{job_id}: lipsesc {lipsa}.")

    copie = folder / "idee_inainte_reguli.json"
    if not copie.is_file():
        copie.write_text(salvata.model_dump_json(indent=2), encoding="utf-8")
    clip = folder / "clip.mp4"
    if clip.is_file() and not (folder / "clip_v1.mp4").is_file():
        clip.rename(folder / "clip_v1.mp4")

    return monteaza_film(salvata, folder)


def monteaza_film(salvata: IdeeSalvata, folder: Path) -> Path:
    """Montajul final din video-urile planurilor, cu regulile actuale de tăiere (ideea se actualizează)."""
    surse = surse_film(folder, len(salvata.idee.planuri))
    maxime = {n: durata_video(cale) for n, cale in enumerate(surse, start=1)}
    salvata = reaplica_reguli(salvata, maxime)
    if salvata.format == "ugc":  # rețeta ugc: textul nu acoperă nicio față (controlul de calitate îl mută)
        pozitii = pozitii_text_automat(salvata, surse, folder)
        salvata = salvata.model_copy(update={"regie": salvata.regie.model_copy(update={"pozitii_text": pozitii})})
    stocare.salveaza_idee(salvata)
    return monteaza_idee(salvata, surse, folder / "clip.mp4", ambianta_film(salvata, folder))


def salveaza_prompturi(folder: Path, prompturi: list[str]) -> None:
    (folder / FISIER_PROMPTURI).write_text(json.dumps(prompturi, ensure_ascii=False, indent=2), encoding="utf-8")


def prompturi_folosite(folder: Path, storyboard: Job, numar: int) -> list[str] | None:
    """Prompturile cu care s-a generat filmul: din folderul lui, altfel cele aprobate lângă storyboard."""
    cale = folder / FISIER_PROMPTURI
    if cale.is_file() and len(prompturi := json.loads(cale.read_text("utf-8"))) == numar:
        return prompturi
    return prompturi_aprobate(storyboard, numar)


def imagini_start(storyboard: Job, numar: int) -> dict[int, Path]:
    """Planul → imaginea lui din storyboard (primul cadru al video-ului)."""
    folder = setari().dir_output / storyboard.job
    return {n: gasite[0] for n in range(1, numar + 1) if (gasite := sorted(folder.glob(f"plan_{n:02d}.*")))}


def control_film(job_id: str) -> RaportControl:
    """Controlul de calitate al unui film generat; verdictul se salvează în job (fără credite)."""
    from app.services import joburi  # import local: joburi importă film

    job = joburi.citeste(job_id)
    storyboard = joburi.citeste(job.storyboard_job or "")
    salvata = stocare.citeste_idee(job.idee_id)
    folder = joburi.dir_job(job_id)
    numar = len(salvata.idee.planuri)
    prompturi = prompturi_folosite(folder, storyboard, numar) or [p.miscare for p in salvata.idee.planuri]
    raport = controleaza(salvata, surse_film(folder, numar), imagini_start(storyboard, numar), prompturi, folder)
    joburi.actualizeaza(job_id, control_calitate=raport)
    return raport


def cost_regenerare(salvata: IdeeSalvata, planuri: list[int]) -> dict[int, tuple[str, int, int]]:
    """Plan → (modelul, durata, creditele estimate) pentru un video nou al planului."""
    modele, durate = modele_planuri(salvata), durate_video(salvata)
    return {n: (modele[n].slug, durate[n], durate[n] * modele[n].cost_pe_secunda) for n in planuri}


def regenereaza_dupa_control(job_id: str, planuri: list[int]) -> Path:
    """Regenerează o singură dată planurile marcate la control, cu promptul corectat, apoi remontează.

    Doar la cerere explicită (costă credite). Video-urile vechi rămân ca `video_NN_v1.mp4`; dacă un plan
    nou eșuează, se folosește din nou cel vechi."""
    from app.services import joburi  # import local: joburi importă film

    job = joburi.citeste(job_id)
    if job.control_calitate is None:
        raise EroareGenerare(f"{job_id} nu are încă un control de calitate.")
    if deja := sorted(set(planuri) & set(job.planuri_regenerate)):
        raise EroareGenerare(f"Planurile {deja} au fost deja regenerate o dată.")
    verdicte = {v.plan: v for v in job.control_calitate.planuri}
    if fara_prompt := [n for n in planuri if n not in verdicte or not verdicte[n].prompt_corectat]:
        raise EroareGenerare(f"Planurile {fara_prompt} nu au prompt corectat.")

    folder = joburi.dir_job(job_id)
    for n in planuri:
        (folder / f"video_{n:02d}.mp4").rename(folder / f"video_{n:02d}_v1.mp4")
    joburi.actualizeaza(job_id, planuri_regenerate=sorted({*job.planuri_regenerate, *planuri}))
    try:
        return reia_film(job_id, {n: verdicte[n].prompt_corectat for n in planuri})
    except EroareGenerare:
        for n in planuri:
            video = folder / f"video_{n:02d}.mp4"
            if not video.is_file():
                log.warning("%s: planul %d nu s-a regenerat; păstrez video-ul vechi.", job_id, n)
                (folder / f"video_{n:02d}_v1.mp4").rename(video)
        monteaza_film(stocare.citeste_idee(job.idee_id), folder)
        raise


class OprireLaControl(EroareGenerare):
    """Un cadru al filmului legat are defecte: generarea se oprește înaintea cadrului următor (care ar porni
    din ultimul lui frame), ca omul să decidă dacă și cum se reface."""


def genereaza_film_legat(
    salvata: IdeeSalvata,
    storyboard: Job,
    folder: Path,
    raporteaza: Raporteaza,
    identificatori: list[str],
    ids_video: dict[int, str],
    pana_la: int | None = None,
) -> Path | None:
    """Filmul legat: cadrele unul după altul, fiecare pornind din ultimul frame al celui anterior și terminându-se
    pe imaginea-cheie lui; după fiecare, controlul de calitate (oprire la defecte). Sunetele de ambianță se
    generează în paralel. Cadrele deja generate (reluare) se păstrează. Întoarce clipul montat sau, cu
    `pana_la` (pauză pentru verificare), None după cadrul acela."""
    from app.services.inlantuire import (
        citeste_chei,  # import local: inlantuire importă generare
    )

    folder.mkdir(parents=True, exist_ok=True)
    numar = len(salvata.idee.planuri)
    raporteaza(2, "verific creditele")
    if (sold := magnific.sold_credite()) < (necesar := estimeaza_credite_film(salvata)):
        raise EroareGenerare(f"Credite insuficiente: {sold} disponibile, {necesar} necesare.")
    dir_storyboard = setari().dir_output / storyboard.job
    chei = citeste_chei(dir_storyboard)
    imagini_chei = {k: next(dir_storyboard.glob(f"cheie_{k}.*"), None) for k in chei}
    prompturi = prompturi_folosite(folder, storyboard, numar) or prompturi_video(salvata)
    salveaza_prompturi(folder, prompturi)

    with ThreadPoolExecutor(max_workers=1) as executor:
        sunete = executor.submit(genereaza_sunete, salvata, folder, identificatori)
        for n in range(1, (pana_la or numar) + 1):
            video = folder / f"video_{n:02d}.mp4"
            if video.is_file() and n in ids_video:
                continue
            raporteaza(5 + 80 * (n - 1) // numar, f"cadrul {n}/{numar}")
            start, din_video = (chei[0], False) if n == 1 else (ids_video[n - 1], True)
            model = modele_planuri(salvata)[n]
            parametri = magnific.parametri_video(
                model.slug, prompturi[n - 1], start, durate_video(salvata)[n], model.rezolutie, False,
                din_video=din_video, final=chei.get(n),
            )
            try:
                identificator, video = magnific.genereaza_video(parametri, folder / f"video_{n:02d}")
            except magnific.EroareMagnific as exc:
                if exc.identificator:
                    identificatori.append(exc.identificator)
                raise
            identificatori.append(identificator)
            ids_video[n] = identificator
            raporteaza(5 + 80 * n // numar, f"control cadrul {n}")
            verdict = controleaza_cadru(
                salvata, n, video, imagini_chei.get(n - 1) if n == 1 else None, imagini_chei.get(n), prompturi[n - 1], folder,
                salvata.regie.control_extra.get(n, ""),
            )
            if verdict.regenerare:
                defecte = "; ".join(d.descriere for d in verdict.defecte if d.vizibil)
                raise OprireLaControl(f"Cadrul {n} are defecte vizibile: {defecte}")
        sunete.result()

    if pana_la is not None and pana_la < numar:
        return None
    raporteaza(90, "montaj")
    return monteaza_film(salvata, folder)


def genereaza_sunete(salvata: IdeeSalvata, folder: Path, identificatori: list[str]) -> list[Path]:
    """Sunetele de ambianță ale regiei (`sfx_NN`), în paralel; cele deja descărcate se păstrează."""
    sarcini: dict[int, Sarcina] = {
        k: partial(magnific.genereaza_sfx, sunet.prompt, sunet.durata, folder / f"sfx_{k:02d}")
        for k, sunet in enumerate(salvata.regie.sunete, start=1)
        if not next(folder.glob(f"sfx_{k:02d}.*"), None)
    }
    if sarcini:
        ruleaza_in_paralel(sarcini, len(sarcini), lambda p, e: log.info("Sunete: %s", e), "generez sunetele", identificatori, {})
    return [next(folder.glob(f"sfx_{k:02d}.*")) for k in range(1, len(salvata.regie.sunete) + 1)]


def ambianta_film(salvata: IdeeSalvata, folder: Path) -> list[PistaAmbianta]:
    """Pistele de ambianță ale montajului, din sunetele regiei deja generate în folderul filmului."""
    piste = []
    for k, sunet in enumerate(salvata.regie.sunete, start=1):
        if fisier := next(folder.glob(f"sfx_{k:02d}.*"), None):
            piste.append(PistaAmbianta(fisier=fisier, de_la=sunet.de_la, pana_la=sunet.pana_la, volum=sunet.volum,
                                       fade_in=sunet.fade_in, fade_out=sunet.fade_out))
    return piste
