"""Rutele GET /talente, POST /potrivire-talente și POST /profil-brand (CONTRACT.md, secțiunea 5)."""

from fastapi import APIRouter

from app.models.talente import (
    BrandInput,
    CatalogPublic,
    PotrivireCerere,
    ProfilBrand,
    RaspunsPotrivire,
)
from app.services.talente.catalog import catalog_public
from app.services.talente.potrivire import potriveste
from app.services.talente.profil_brand import profileaza

router = APIRouter(tags=["potrivire talente"])


@router.get("/talente", response_model=CatalogPublic)
def talente() -> CatalogPublic:
    return catalog_public()


@router.post("/potrivire-talente", response_model=RaspunsPotrivire)
def potrivire_talente(cerere: PotrivireCerere) -> RaspunsPotrivire:
    # `def`, nu `async def`: FastAPI o rulează într-un thread, deci serverul nu se blochează cât așteaptă după Claude
    return potriveste(cerere)


@router.post("/profil-brand", response_model=ProfilBrand)
def profil_brand(cerere: BrandInput) -> ProfilBrand:
    """Doar profilul (pentru ecranul de confirmare a valorilor); același cache ca /potrivire-talente."""
    return profileaza(cerere)
