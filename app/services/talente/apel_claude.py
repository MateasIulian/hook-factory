"""Apelurile modulului către Claude: aceleași opțiuni (Sonnet, effort low) și un termen comun pe cerere."""

import time
from dataclasses import dataclass, field

from app.services.claude import Optiuni
from app.services.talente.config import (
    EFFORT_CLAUDE,
    MIN_APEL_S,
    MODEL_CLAUDE,
    TIMEOUT_APEL_S,
)


@dataclass
class Termen:
    """Bugetul de timp al unei cereri: apelurile care nu mai încap trec pe fallback."""

    secunde: float
    start: float = field(default_factory=time.monotonic)

    def ramas(self) -> float:
        return self.secunde - (time.monotonic() - self.start)


def optiuni(termen: Termen) -> Optiuni | None:
    """Opțiunile următorului apel, cu timeout-ul tăiat la timpul rămas; None dacă nu mai e timp."""
    ramas = termen.ramas()
    if ramas < MIN_APEL_S:
        return None
    return Optiuni(model=MODEL_CLAUDE, effort=EFFORT_CLAUDE, timeout_s=int(min(TIMEOUT_APEL_S, ramas)))
