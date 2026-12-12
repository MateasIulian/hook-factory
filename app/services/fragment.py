"""Alegerea fragmentelor candidate: ferestrele cu cea mai mare energie medie."""

import logging

import numpy as np

from app.models.idei import CandidatFragment
from app.models.piesa import AnalizaAudio

log = logging.getLogger(__name__)


class FragmentImposibil(Exception):
    """Piesa e mai scurtă decât durata cerută."""


def candidati_fragment(analiza: AnalizaAudio, durata: float, numar: int = 3) -> list[CandidatFragment]:
    """Primii `numar` candidați, descrescător după energie, distanțați cu cel puțin durata/2."""
    if analiza.durata < durata:
        raise FragmentImposibil(f"Piesa are {analiza.durata:.0f} s, mai puțin decât {durata} s.")

    medii = _energii_medii(analiza.energie, int(round(durata / analiza.pas_energie)))
    candidati: list[CandidatFragment] = []
    for index in np.argsort(-medii, kind="stable"):
        start = _lipeste_de_beat(index * analiza.pas_energie, analiza.beaturi, analiza.durata - durata)
        if all(abs(start - c.start) >= durata / 2 for c in candidati):
            candidati.append(_candidat(start, durata, float(medii[index])))
        if len(candidati) == numar:
            break

    log.info("Candidați pentru %s s: %s", durata, [(c.start, c.energie_medie) for c in candidati])
    return candidati


def _energii_medii(energie: list[float], fereastra: int) -> np.ndarray:
    """Media energiei pe fiecare fereastră glisantă de `fereastra` valori."""
    valori = np.asarray(energie, dtype=float)
    fereastra = max(1, min(fereastra, valori.size))
    cumulat = np.concatenate([[0.0], np.cumsum(valori)])
    return (cumulat[fereastra:] - cumulat[:-fereastra]) / fereastra


def _lipeste_de_beat(start: float, beaturi: list[float], start_maxim: float) -> float:
    """Cel mai apropiat beat de `start` care încape în piesă; altfel `start` limitat."""
    posibile = [b for b in beaturi if b <= start_maxim]
    if not posibile:
        return round(min(start, start_maxim), 3)
    return min(posibile, key=lambda b: abs(b - start))


def _candidat(start: float, durata: float, energie: float) -> CandidatFragment:
    return CandidatFragment(start=round(start, 3), final=round(start + durata, 3), energie_medie=round(energie, 3))
