"""Cererile panoului agenției în data/cereri.json: citire și scriere atomică, sub lock.

Lock-ul e dublu: unul pentru firele serverului și unul pe fișier (fcntl), pentru alte procese
(de exemplu scriptul care resetează cererile demo). Scrierea trece printr-un fișier temporar și `os.replace`,
deci fișierul nu rămâne niciodată scris pe jumătate.
"""

import fcntl
import os
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from pydantic import TypeAdapter

from app.config import RADACINA
from app.models.cereri import Cerere

CALE_CERERI = RADACINA / "data" / "cereri.json"
CALE_DEMO = RADACINA / "data" / "cereri_demo.json"

_lista = TypeAdapter(list[Cerere])
_fire = threading.Lock()


@contextmanager
def blocat(cale: Path) -> Iterator[None]:
    """Un singur scriitor odată: în proces (fire) și între procese (fcntl pe `<fișier>.lock`)."""
    cale.parent.mkdir(parents=True, exist_ok=True)
    with _fire, open(cale.with_suffix(cale.suffix + ".lock"), "w") as lacat:
        fcntl.flock(lacat, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lacat, fcntl.LOCK_UN)


def citeste_fisier(cale: Path) -> list[Cerere]:
    if not cale.is_file():
        return []
    return _lista.validate_json(cale.read_bytes())


def scrie_atomic(cale: Path, cereri: list[Cerere]) -> None:
    descriptor, temporar = tempfile.mkstemp(dir=cale.parent, prefix=cale.name, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as fisier:
            fisier.write(_lista.dump_json(cereri, indent=1))
            fisier.flush()
            os.fsync(fisier.fileno())
        os.replace(temporar, cale)
    except BaseException:
        Path(temporar).unlink(missing_ok=True)
        raise


def citeste() -> list[Cerere]:
    with blocat(CALE_CERERI):
        return citeste_fisier(CALE_CERERI)


def modifica[T](schimbare: Callable[[list[Cerere]], T]) -> T:
    """Citește, aplică `schimbare` pe listă (pe loc) și scrie, totul sub același lock; întoarce rezultatul ei."""
    with blocat(CALE_CERERI):
        cereri = citeste_fisier(CALE_CERERI)
        rezultat = schimbare(cereri)
        scrie_atomic(CALE_CERERI, cereri)
        return rezultat


def reseteaza_din_demo() -> int:
    """data/cereri.json devine copia cererilor demo (validate); întoarce câte sunt."""
    demo = citeste_fisier(CALE_DEMO)
    with blocat(CALE_CERERI):
        scrie_atomic(CALE_CERERI, demo)
    return len(demo)
