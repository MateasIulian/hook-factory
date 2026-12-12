"""Joburile de generare: pornesc în fundal, starea stă în memorie și în output/<job>/job.json."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.config import setari
from app.models.idei import IdeeSalvata
from app.models.job import Job
from app.services import magnific, stocare
from app.services.film import (
    control_film,
    estimeaza_credite_film,
    genereaza_film,
    genereaza_film_legat,
)
from app.services.generare import estimeaza_credite, genereaza_storyboard

log = logging.getLogger(__name__)

_joburi: dict[str, Job] = {}
_blocare = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=setari().joburi_in_paralel, thread_name_prefix="job")


class JobInexistent(Exception):
    """Nu există job cu acest ID."""


class LimitaDepasita(Exception):
    """Estimarea de credite depășește limita pe job."""


class StoryboardInvalid(Exception):
    """La etapa film: storyboard-ul lipsește, nu e gata sau e al altei idei."""


def dir_job(job_id: str) -> Path:
    return setari().dir_output / job_id


def porneste(idee_id: str, etapa: str = "storyboard", storyboard_job: str | None = None) -> Job:
    """Verifică limita (și, la film, storyboard-ul aprobat), creează jobul și îl pornește în fundal."""
    job = creeaza(idee_id, etapa, storyboard_job)
    storyboard = citeste(job.storyboard_job) if job.storyboard_job else None
    _executor.submit(ruleaza, job.job, stocare.citeste_idee(idee_id), storyboard)
    return job


def creeaza(idee_id: str, etapa: str = "storyboard", storyboard_job: str | None = None) -> Job:
    """Verifică limita (și, la film, storyboard-ul aprobat) și creează jobul, fără să-l pornească."""
    salvata = stocare.citeste_idee(idee_id)
    storyboard = storyboard_aprobat(idee_id, storyboard_job) if etapa == "film" else None
    estimare = estimeaza_credite_film(salvata) if storyboard else estimeaza_credite(salvata)
    if estimare > setari().limita_credite_job:
        raise LimitaDepasita(f"Clipul ar costa ~{estimare} credite, peste limita de {setari().limita_credite_job}.")

    job = Job(
        job=stocare.genereaza_id("j"),
        idee_id=idee_id,
        tip="film" if storyboard else "storyboard",
        stare="in_lucru",
        progres=0,
        etapa="în așteptare",
        credite_estimate=estimare,
        storyboard_job=storyboard.job if storyboard else None,
        pornit_la=time.time(),
    )
    salveaza(job)
    log.info("Job %s (%s) creat pentru %s (~%d credite)", job.job, job.tip, idee_id, estimare)
    return job


def continua_film_legat(job_id: str, pana_la: int | None = None) -> Path | None:
    """Rulează (sau reia) un film legat în firul curent, până la cadrul `pana_la` (pauză de verificare) sau
    până la capăt. Cadrele deja generate se păstrează. Întoarce clipul sau None la pauză."""
    job = citeste(job_id)
    salvata = stocare.citeste_idee(job.idee_id)
    storyboard = citeste(job.storyboard_job or "")
    identificatori, ids = list(job.identificatori), dict(job.planuri_ids)

    def raporteaza(progres: int, etapa: str) -> None:
        actualizeaza(job_id, stare="in_lucru", progres=progres, etapa=etapa, eroare=None,
                     identificatori=list(identificatori), planuri_ids=dict(ids))

    try:
        clip = genereaza_film_legat(salvata, storyboard, dir_job(job_id), raporteaza, identificatori, ids, pana_la)
    except Exception as exc:
        actualizeaza(job_id, stare="eroare", eroare=str(exc)[:500], identificatori=identificatori, planuri_ids=ids,
                     cost_credite=cost_sigur(identificatori))
        raise
    cost = cost_sigur(identificatori)
    if clip is None:
        actualizeaza(job_id, etapa=f"pauză după cadrul {pana_la}", identificatori=identificatori, planuri_ids=ids,
                     cost_credite=cost)
        return None
    actualizeaza(job_id, stare="gata", progres=100, etapa="gata", video=url_output(job_id, clip),
                 identificatori=identificatori, planuri_ids=ids, cost_credite=cost)
    return clip


def storyboard_aprobat(idee_id: str, storyboard_job: str | None) -> Job:
    """Storyboard-ul trimis la etapa film: trebuie să existe, să fie gata și să fie al aceleiași idei."""
    if not storyboard_job:
        raise StoryboardInvalid("Etapa „film” cere `storyboard_job` (storyboard-ul aprobat).")
    storyboard = citeste(storyboard_job)
    if storyboard.tip != "storyboard" or storyboard.stare != "gata" or storyboard.idee_id != idee_id:
        raise StoryboardInvalid(f"{storyboard_job} nu e un storyboard gata pentru ideea {idee_id}.")
    return storyboard


def ruleaza(job_id: str, salvata: IdeeSalvata, storyboard: Job | None = None) -> None:
    identificatori: list[str] = []
    ids_planuri: dict[int, str] = {}

    def raporteaza(progres: int, etapa: str) -> None:
        actualizeaza(job_id, progres=progres, etapa=etapa, identificatori=list(identificatori), planuri_ids=dict(ids_planuri))

    try:
        imagini: list[Path] = []
        if storyboard and salvata.regie.inlantuit:  # film legat: control pe fiecare cadru, în timpul generării
            clip = genereaza_film_legat(salvata, storyboard, dir_job(job_id), raporteaza, identificatori, ids_planuri)
        elif storyboard:
            clip = genereaza_film(salvata, storyboard, dir_job(job_id), raporteaza, identificatori, ids_planuri)
            raporteaza(90, "control de calitate")
            control_sigur(job_id)
        else:
            clip, imagini = genereaza_storyboard(salvata, dir_job(job_id), raporteaza, identificatori, ids_planuri)
        raporteaza(95, "calculez costul")
        actualizeaza(
            job_id,
            stare="gata",
            progres=100,
            etapa="gata",
            video=url_output(job_id, clip),
            imagini=[url_output(job_id, imagine) for imagine in imagini],
            cost_credite=cost_sigur(identificatori),
        )
    except Exception as exc:
        log.exception("Job %s eșuat", job_id)
        actualizeaza(job_id, stare="eroare", eroare=str(exc)[:500], cost_credite=cost_sigur(identificatori))
    finally:
        job = citeste(job_id)
        actualizeaza(
            job_id, identificatori=identificatori, planuri_ids=ids_planuri, durata_s=round(time.time() - job.pornit_la, 1)
        )
        log.info("Job %s: %s în %.0f s, %s credite", job_id, job.stare, time.time() - job.pornit_la, job.cost_credite)


def control_sigur(job_id: str) -> None:
    """Controlul de calitate după generarea video; dacă eșuează, filmul rămâne valabil."""
    try:
        control_film(job_id)
    except Exception:
        log.exception("Controlul de calitate pentru %s a eșuat", job_id)


def url_output(job_id: str, fisier: Path) -> str:
    return f"/output/{job_id}/{fisier.name}"


def cost_sigur(identificatori: list[str]) -> int | None:
    """Costul real din Magnific; None dacă nu se poate citi (nu oprește jobul)."""
    if not identificatori:
        return 0
    try:
        return magnific.cost_real(identificatori)
    except Exception:
        log.exception("Nu pot citi costul real pentru %s", identificatori)
        return None


def salveaza(job: Job) -> None:
    folder = dir_job(job.job)
    folder.mkdir(parents=True, exist_ok=True)
    with _blocare:
        _joburi[job.job] = job
        (folder / "job.json").write_text(job.model_dump_json(indent=2), encoding="utf-8")


def actualizeaza(job_id: str, **campuri: object) -> Job:
    job = citeste(job_id).model_copy(update=campuri)
    salveaza(job)
    return job


def citeste(job_id: str) -> Job:
    with _blocare:
        if job_id in _joburi:
            return _joburi[job_id]
    fisier = dir_job(job_id) / "job.json"
    if not fisier.is_file():
        raise JobInexistent(job_id)
    return Job.model_validate_json(fisier.read_text("utf-8"))
