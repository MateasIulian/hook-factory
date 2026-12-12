"""Alegerea fragmentelor candidate: ferestrele cu cea mai mare energie medie."""

import logging

import numpy as np

from app.models.idei import CandidatFragment
from app.models.piesa import AnalizaAudio, Vers

log = logging.getLogger(__name__)

FEREASTRA_SALT = 1.0  # secunde de comparat înainte și după fiecare punct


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
            moment = moment_cheie(analiza, start, durata)
            candidati.append(_candidat(start, durata, float(medii[index]), moment))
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


def moment_cheie(analiza: AnalizaAudio, start: float, durata: float) -> float:
    """Secunda (de la `start`) cu cel mai mare salt de energie: probabil intrarea refrenului sau drop-ul.

    Compară energia medie din secunda de după fiecare punct cu cea din secunda de dinainte,
    apoi lipește rezultatul de cel mai apropiat beat din fragment."""
    pas = analiza.pas_energie
    energie = np.asarray(analiza.energie, dtype=float)
    fereastra = max(1, round(FEREASTRA_SALT / pas))
    inceput, sfarsit = round(start / pas), round((start + durata) / pas)
    salturi = [
        (energie[i : i + fereastra].mean() - energie[i - fereastra : i].mean(), i)
        for i in range(max(inceput + fereastra, fereastra), min(sfarsit, energie.size - fereastra))
    ]
    if not salturi:
        return 0.0
    _, index = max(salturi)
    moment = index * pas
    beaturi = [b for b in analiza.beaturi if start <= b <= start + durata]
    if beaturi:
        moment = min(beaturi, key=lambda b: abs(b - moment))
    return round(moment - start, 3)


def _candidat(start: float, durata: float, energie: float, moment: float) -> CandidatFragment:
    return CandidatFragment(
        start=round(start, 3), final=round(start + durata, 3), energie_medie=round(energie, 3), moment_cheie=moment
    )


def versuri_in_fragment(versuri: list[Vers], start: float, final: float) -> list[Vers]:
    """Versurile care se aud în fragment, cu timpii relativi la începutul clipului (tăiați la margini)."""
    return [
        Vers(de_la=round(max(v.de_la, start) - start, 2), pana_la=round(min(v.pana_la, final) - start, 2), text=v.text)
        for v in versuri
        if v.pana_la > start and v.de_la < final
    ]
