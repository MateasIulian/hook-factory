"""Rutele GET /talente, GET /vocabular, POST /potrivire-talente și POST /profil-brand (CONTRACT.md, secțiunea 5)."""

from fastapi import APIRouter

from app.models.talente import (
    CatalogPublic,
    PotrivireCerere,
    ProfilBrand,
    ProfilCerere,
    RaspunsPotrivire,
    VocabularPublic,
)
from app.services.talente import vocabular
from app.services.talente.catalog import catalog_public
from app.services.talente.potrivire import potriveste
from app.services.talente.profil_brand import profileaza

router = APIRouter(tags=["potrivire talente"])


@router.get("/talente", response_model=CatalogPublic)
def talente() -> CatalogPublic:
    return catalog_public()


@router.get("/vocabular", response_model=VocabularPublic)
def vocabular_permis() -> VocabularPublic:
    return VocabularPublic(
        valori=vocabular.valori(), tonuri=vocabular.tonuri(), categorii_brand=vocabular.categorii_brand()
    )


@router.post("/potrivire-talente", response_model=RaspunsPotrivire)
def potrivire_talente(cerere: PotrivireCerere) -> RaspunsPotrivire:
    # `def`, nu `async def`: FastAPI o rulează într-un thread, deci serverul nu se blochează cât așteaptă după Claude
    return potriveste(cerere)


@router.post("/profil-brand", response_model=ProfilBrand)
def profil_brand(cerere: ProfilCerere) -> ProfilBrand:
    """Doar profilul (pentru ecranul de confirmare a valorilor); același cache ca /potrivire-talente."""
    return profileaza(cerere, reimprospateaza=cerere.reimprospateaza)
