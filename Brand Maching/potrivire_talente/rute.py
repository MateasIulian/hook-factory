"""Rutele GET /talente și POST /potrivire-talente (CONTRACT.md, secțiunea 5)."""

from fastapi import APIRouter

from potrivire_talente.catalog import catalog_public
from potrivire_talente.modele import CatalogPublic, PotrivireCerere, RaspunsPotrivire
from potrivire_talente.potrivire import potriveste

router = APIRouter(tags=["potrivire talente"])


@router.get("/talente", response_model=CatalogPublic)
def talente() -> CatalogPublic:
    return catalog_public()


@router.post("/potrivire-talente", response_model=RaspunsPotrivire)
def potrivire_talente(cerere: PotrivireCerere) -> RaspunsPotrivire:
    # `def`, nu `async def`: FastAPI o rulează într-un thread, deci serverul nu se blochează cât așteaptă după Claude
    return potriveste(cerere)
