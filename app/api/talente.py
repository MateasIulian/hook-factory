"""Rutele GET /talente și POST /potrivire-talente (CONTRACT.md, secțiunea 5)."""

from fastapi import APIRouter

from app.models.talente import CatalogPublic, PotrivireCerere, RaspunsPotrivire
from app.services.talente.catalog import catalog_public
from app.services.talente.potrivire import potriveste

router = APIRouter(tags=["potrivire talente"])


@router.get("/talente", response_model=CatalogPublic)
def talente() -> CatalogPublic:
    return catalog_public()


@router.post("/potrivire-talente", response_model=RaspunsPotrivire)
def potrivire_talente(cerere: PotrivireCerere) -> RaspunsPotrivire:
    # `def`, nu `async def`: FastAPI o rulează într-un thread, deci serverul nu se blochează cât așteaptă după Claude
    return potriveste(cerere)
