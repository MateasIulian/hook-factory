"""Rutele POST /genereaza și GET /clipuri/{job}."""

from fastapi import APIRouter, HTTPException

from app.models.job import GenereazaCerere, GenereazaRaspuns, JobPublic
from app.services import joburi
from app.services.stocare import IdeeInexistenta

router = APIRouter()


@router.post("/genereaza", response_model=GenereazaRaspuns)
def genereaza(cerere: GenereazaCerere) -> GenereazaRaspuns:
    try:
        job = joburi.porneste(cerere.idee_id, cerere.etapa, cerere.storyboard_job)
    except IdeeInexistenta as exc:
        raise HTTPException(404, f"Ideea {cerere.idee_id} nu există.") from exc
    except joburi.LimitaDepasita as exc:
        raise HTTPException(400, str(exc)) from exc
    except joburi.StoryboardInvalid as exc:
        raise HTTPException(400, str(exc)) from exc
    except joburi.JobInexistent as exc:
        raise HTTPException(404, f"Storyboard-ul {cerere.storyboard_job} nu există.") from exc
    return GenereazaRaspuns(job=job.job, credite_estimate=job.credite_estimate)


@router.get("/clipuri/{job_id}", response_model=JobPublic)
def clipuri(job_id: str) -> JobPublic:
    try:
        return JobPublic.model_validate(joburi.citeste(job_id).model_dump())
    except joburi.JobInexistent as exc:
        raise HTTPException(404, f"Jobul {job_id} nu există.") from exc
