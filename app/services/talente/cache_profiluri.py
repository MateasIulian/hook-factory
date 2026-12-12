"""Cache-ul persistent al profilurilor de brand (data/cache_profiluri.json, ignorat de git).

Același brand primește mereu același profil, și după repornirea serverului, ca demo-ul să fie reproductibil.
Cheia e calculată în profil_brand.py (nume, site, produs, public țintă).
"""

import logging

from pydantic import TypeAdapter, ValidationError

from app.config import RADACINA
from app.models.talente import ProfilBrand
from app.services.talente.fisiere import blocat, scrie_atomic

log = logging.getLogger(__name__)

CALE_CACHE = RADACINA / "data" / "cache_profiluri.json"

_profiluri = TypeAdapter(dict[str, ProfilBrand])


def _citeste_fisier() -> dict[str, ProfilBrand]:
    if not CALE_CACHE.is_file():
        return {}
    try:
        return _profiluri.validate_json(CALE_CACHE.read_bytes())
    except ValidationError:
        log.warning("Cache-ul de profiluri nu se poate citi; îl ignor (se reface la următoarele profiluri)")
        return {}


def citeste(cheie: str) -> ProfilBrand | None:
    with blocat(CALE_CACHE):
        return _citeste_fisier().get(cheie)


def salveaza(cheie: str, profil: ProfilBrand) -> None:
    with blocat(CALE_CACHE):
        profiluri = _citeste_fisier()
        profiluri[cheie] = profil
        scrie_atomic(CALE_CACHE, _profiluri.dump_json(profiluri, indent=1))
