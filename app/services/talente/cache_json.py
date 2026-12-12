"""Cache persistent cheie → valoare într-un fișier JSON din data/ (ignorat de git), cu lock și scriere atomică.

Folosit pentru profilurile de brand și pentru explicații: același brand primește același răspuns și după
repornirea serverului, ca demo-ul să fie reproductibil și rapid.
"""

import logging
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from app.services.talente.fisiere import blocat, scrie_atomic

log = logging.getLogger(__name__)


class CacheJson[T]:
    def __init__(self, cale: Path, tip_valoare: Any) -> None:
        self.cale = cale
        self._adaptor: TypeAdapter[dict[str, T]] = TypeAdapter(dict[str, tip_valoare])

    def _toate(self) -> dict[str, T]:
        if not self.cale.is_file():
            return {}
        try:
            return self._adaptor.validate_json(self.cale.read_bytes())
        except ValidationError:
            log.warning("Cache-ul %s nu se poate citi; îl ignor (se reface la următoarele răspunsuri)", self.cale.name)
            return {}

    def citeste(self, cheie: str) -> T | None:
        with blocat(self.cale):
            return self._toate().get(cheie)

    def salveaza(self, cheie: str, valoare: T) -> None:
        with blocat(self.cale):
            toate = self._toate()
            toate[cheie] = valoare
            scrie_atomic(self.cale, self._adaptor.dump_json(toate, indent=1))
