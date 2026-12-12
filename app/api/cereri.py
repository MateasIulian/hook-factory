"""Rutele panoului agenției GTU (CONTRACT.md, secțiunea 6): /cereri."""

from fastapi import APIRouter, HTTPException, status

from app.models.cereri import (
    ActualizareCerere,
    Cerere,
    CerereNoua,
    ListaCereri,
    StatisticiCereri,
    StatusCerere,
)
from app.services.talente import cereri

router = APIRouter(tags=["panoul agenției"])


@router.post("/cereri", response_model=Cerere, status_code=status.HTTP_201_CREATED)
def trimite_cerere(noua: CerereNoua) -> Cerere:
    try:
        return cereri.creeaza(noua)
    except cereri.DateInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/cereri", response_model=ListaCereri)
def lista_cereri(status: StatusCerere | None = None) -> ListaCereri:
    return ListaCereri(cereri=cereri.lista(status))


@router.get("/cereri/statistici", response_model=StatisticiCereri)  # înaintea /cereri/{cerere_id}
def statistici_cereri() -> StatisticiCereri:
    return cereri.statistici_curente()


@router.get("/cereri/{cerere_id}", response_model=Cerere)
def detaliu_cerere(cerere_id: str) -> Cerere:
    try:
        return cereri.detaliu(cerere_id)
    except cereri.CerereInexistenta as exc:
        raise HTTPException(404, f"Cererea {cerere_id} nu există.") from exc


@router.patch("/cereri/{cerere_id}", response_model=Cerere)
def actualizeaza_cerere(cerere_id: str, schimbare: ActualizareCerere) -> Cerere:
    try:
        return cereri.actualizeaza(cerere_id, schimbare)
    except cereri.CerereInexistenta as exc:
        raise HTTPException(404, f"Cererea {cerere_id} nu există.") from exc
    except cereri.TranzitieInvalida as exc:
        raise HTTPException(409, str(exc)) from exc
    except cereri.DateInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
