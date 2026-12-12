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
from app.services.generare import estimeaza_credite, genereaza_storyboard

log = logging.getLogger(__name__)

_joburi: dict[str, Job] = {}
_blocare = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=setari().joburi_in_paralel, thread_name_prefix="job")


class JobInexistent(Exception):
    """Nu există job cu acest ID."""


class LimitaDepasita(Exception):
    """Estimarea de credite depășește limita pe job."""


class EtapaNeimplementata(Exception):
    """Etapa „film” (image-to-video) nu e implementată încă."""


def dir_job(job_id: str) -> Path:
    return setari().dir_output / job_id


def porneste(idee_id: str, etapa: str = "storyboard") -> Job:
    """Verifică limita, creează jobul și îl pornește în fundal."""
    if etapa == "film":
        raise EtapaNeimplementata("Etapa „film” (video pe storyboard-ul aprobat) nu e implementată încă.")
    salvata = stocare.citeste_idee(idee_id)
    estimare = estimeaza_credite(salvata)
    if estimare > setari().limita_credite_job:
        raise LimitaDepasita(f"Clipul ar costa ~{estimare} credite, peste limita de {setari().limita_credite_job}.")

    job = Job(
        job=stocare.genereaza_id("j"),
        idee_id=idee_id,
        stare="in_lucru",
        progres=0,
        etapa="în așteptare",
        credite_estimate=estimare,
        pornit_la=time.time(),
    )
    salveaza(job)
    _executor.submit(ruleaza, job.job, salvata)
    log.info("Job %s pornit pentru %s (~%d credite)", job.job, idee_id, estimare)
    return job


def ruleaza(job_id: str, salvata: IdeeSalvata) -> None:
    identificatori: list[str] = []

    def raporteaza(progres: int, etapa: str) -> None:
        actualizeaza(job_id, progres=progres, etapa=etapa, identificatori=list(identificatori))

    try:
        clip, imagini = genereaza_storyboard(salvata, dir_job(job_id), raporteaza, identificatori)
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
        actualizeaza(job_id, identificatori=identificatori, durata_s=round(time.time() - job.pornit_la, 1))
        log.info("Job %s: %s în %.0f s, %s credite", job_id, job.stare, time.time() - job.pornit_la, job.cost_credite)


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
