"""Fișierele JSON ale modulului (cererile panoului, cache-ul de profiluri): lock și scriere atomică.

Lock-ul e dublu: unul pentru firele serverului și unul pe fișier (fcntl, `<fișier>.lock`), pentru alte procese
(de exemplu scriptul care resetează cererile demo). Scrierea trece printr-un fișier temporar și `os.replace`,
deci fișierul nu rămâne niciodată scris pe jumătate.
"""

import fcntl
import os
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

_fire = threading.Lock()


@contextmanager
def blocat(cale: Path) -> Iterator[None]:
    """Un singur cititor-scriitor odată: în proces (fire) și între procese (fcntl)."""
    cale.parent.mkdir(parents=True, exist_ok=True)
    with _fire, open(cale.with_suffix(cale.suffix + ".lock"), "w") as lacat:
        fcntl.flock(lacat, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lacat, fcntl.LOCK_UN)


def scrie_atomic(cale: Path, continut: bytes) -> None:
    descriptor, temporar = tempfile.mkstemp(dir=cale.parent, prefix=cale.name, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as fisier:
            fisier.write(continut)
            fisier.flush()
            os.fsync(fisier.fileno())
        os.replace(temporar, cale)
    except BaseException:
        Path(temporar).unlink(missing_ok=True)
        raise
