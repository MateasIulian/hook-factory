"""Cererile panoului agenției în data/cereri.json: citire și scriere atomică, sub lock (vezi fisiere.py)."""

from collections.abc import Callable
from pathlib import Path

from pydantic import TypeAdapter

from app.config import RADACINA
from app.models.cereri import Cerere
from app.services.talente.fisiere import blocat, scrie_atomic

CALE_CERERI = RADACINA / "data" / "cereri.json"
CALE_DEMO = RADACINA / "data" / "cereri_demo.json"

_lista = TypeAdapter(list[Cerere])


def citeste_fisier(cale: Path) -> list[Cerere]:
    if not cale.is_file():
        return []
    return _lista.validate_json(cale.read_bytes())


def scrie(cale: Path, cereri: list[Cerere]) -> None:
    scrie_atomic(cale, _lista.dump_json(cereri, indent=1))


def citeste() -> list[Cerere]:
    with blocat(CALE_CERERI):
        return citeste_fisier(CALE_CERERI)


def modifica[T](schimbare: Callable[[list[Cerere]], T]) -> T:
    """Citește, aplică `schimbare` pe listă (pe loc) și scrie, totul sub același lock; întoarce rezultatul ei.

    Dacă `schimbare` ridică o excepție, nu se scrie nimic."""
    with blocat(CALE_CERERI):
        cereri = citeste_fisier(CALE_CERERI)
        rezultat = schimbare(cereri)
        scrie(CALE_CERERI, cereri)
        return rezultat


def reseteaza_din_demo() -> int:
    """data/cereri.json devine copia cererilor demo (validate); întoarce câte sunt."""
    demo = citeste_fisier(CALE_DEMO)
    with blocat(CALE_CERERI):
        scrie(CALE_CERERI, demo)
    return len(demo)
