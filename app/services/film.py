"""Etapa film: planurile unui storyboard aprobat devin video (image-to-video), apoi montajul final pe beat.

Fiecare plan: imaginea lui din storyboard e primul cadru, `miscare` (tradusă în engleză, cu limbaj de cameră)
e promptul video. Video-urile se generează în paralel (până la `imagini_in_paralel`), iar montajul
taie din ele pe beat, cu momentele calculate în `clip.momente_in_plan`.
"""

import logging
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.baza import SchemaStricta
from app.models.idei import IdeeSalvata
from app.models.job import Job
from app.services import magnific, stocare
from app.services.claude import cere_structurat
from app.services.clip import monteaza_idee
from app.services.generare import (
    EroareGenerare,
    Raporteaza,
    Sarcina,
    ruleaza_in_paralel,
)
from app.services.prompturi_imagini import SISTEM_VIDEO, cerere_prompturi_video

log = logging.getLogger(__name__)


class PrompturiVideo(SchemaStricta):
    prompturi: list[str]


def estimeaza_credite_film(salvata: IdeeSalvata) -> int:
    return len(salvata.idee.planuri) * setari().cost_credite_video


def prompturi_video(salvata: IdeeSalvata) -> list[str]:
    """Promptul video al fiecărui plan, în engleză; dacă Claude greșește numărul, rămâne `miscare`."""
    planuri = salvata.idee.planuri
    raspuns = cere_structurat(SISTEM_VIDEO, cerere_prompturi_video(salvata), PrompturiVideo)
    if len(raspuns.prompturi) != len(planuri):
        log.warning("Prompturi video: %d pentru %d planuri; folosesc `miscare`.", len(raspuns.prompturi), len(planuri))
        return [p.miscare for p in planuri]
    return raspuns.prompturi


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
    prompturi = prompturi_video(salvata)

    s = setari()
    sarcini: dict[int, Sarcina] = {
        n: partial(
            magnific.genereaza_video,
            magnific.parametri_video(
                s.model_video, prompturi[n - 1], imagini[n], s.durata_video_s, s.rezolutie_video, s.video_cu_referinta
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
