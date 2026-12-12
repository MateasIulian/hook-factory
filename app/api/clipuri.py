"""Rutele POST /genereaza și GET /clipuri/{job}."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.acces import baza_publica, cere_cheie, url_complet
from app.models.job import GenereazaCerere, GenereazaRaspuns, JobRaspuns
from app.services import joburi
from app.services.stocare import IdeeInexistenta

router = APIRouter()


@router.post("/genereaza", response_model=GenereazaRaspuns, dependencies=[Depends(cere_cheie)])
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


@router.get("/clipuri/{job_id}", response_model=JobRaspuns)
def clipuri(job_id: str, cerere: Request) -> JobRaspuns:
    try:
        raspuns = JobRaspuns.model_validate(joburi.citeste(job_id).model_dump())
    except joburi.JobInexistent as exc:
        raise HTTPException(404, f"Jobul {job_id} nu există.") from exc
    baza = baza_publica(cerere)
    raspuns.video_url = url_complet(baza, raspuns.video) if raspuns.video else None
    raspuns.imagini_url = [url_complet(baza, imagine) for imagine in raspuns.imagini]
    return raspuns
