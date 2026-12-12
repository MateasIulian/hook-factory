"""Alinierea versurilor corectate de om cu timpii lui Whisper, potrivind cuvintele.

Whisper dă versuri cu timpi, dar cu greșeli; omul corectează textul, eventual cu alt număr de rânduri.
Potrivim cuvintele corectate cu cele transcrise (aliniere de secvențe, cu potrivire aproximativă),
apoi fiecare vers corectat ia timpii primului și ultimului cuvânt potrivit. Versurile fără nicio potrivire
primesc timpi interpolați între vecini, ca să nu se piardă niciun timp.
"""

import unicodedata
from difflib import SequenceMatcher

from app.models.piesa import Vers

PRAG_CUVANT = 0.6  # cât de asemănătoare trebuie să fie două cuvinte ca să le considerăm aceleași
PENALIZARE_SALT = -0.4  # costul unui cuvânt fără pereche (în plus sau lipsă)


def normalizeaza(cuvant: str) -> str:
    """Fără diacritice, punctuație și majuscule: „Mâinile,” → „mainile”."""
    fara_diacritice = unicodedata.normalize("NFKD", cuvant).encode("ascii", "ignore").decode()
    return "".join(c for c in fara_diacritice.casefold() if c.isalnum())


def cuvinte_cu_timp(versuri: list[Vers]) -> list[tuple[str, float, float]]:
    """Cuvintele lui Whisper, cu timpi împărțiți egal în interiorul fiecărui vers."""
    rezultat = []
    for vers in versuri:
        cuvinte = [c for c in vers.text.split() if normalizeaza(c)]
        pas = (vers.pana_la - vers.de_la) / max(len(cuvinte), 1)
        rezultat += [(normalizeaza(c), vers.de_la + i * pas, vers.de_la + (i + 1) * pas) for i, c in enumerate(cuvinte)]
    return rezultat


def asemanare(a: str, b: str) -> float:
    return 1.0 if a == b else SequenceMatcher(None, a, b).ratio()


def potriviri(corectate: list[str], transcrise: list[str]) -> dict[int, int]:
    """Aliniere globală (Needleman–Wunsch): indice cuvânt corectat → indice cuvânt transcris."""
    n, m = len(corectate), len(transcrise)
    scor = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        scor[i][0] = i * PENALIZARE_SALT
    for j in range(1, m + 1):
        scor[0][j] = j * PENALIZARE_SALT
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = asemanare(corectate[i - 1], transcrise[j - 1])
            castig = s if s >= PRAG_CUVANT else -1.0
            scor[i][j] = max(scor[i - 1][j - 1] + castig, scor[i - 1][j] + PENALIZARE_SALT, scor[i][j - 1] + PENALIZARE_SALT)
    perechi: dict[int, int] = {}
    i, j = n, m
    while i > 0 and j > 0:
        s = asemanare(corectate[i - 1], transcrise[j - 1])
        castig = s if s >= PRAG_CUVANT else -1.0
        if scor[i][j] == scor[i - 1][j - 1] + castig and s >= PRAG_CUVANT:
            perechi[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif scor[i][j] == scor[i - 1][j] + PENALIZARE_SALT:
            i -= 1
        else:
            j -= 1
    return perechi


def aliniaza_versuri(text_corectat: str, versuri_whisper: list[Vers]) -> list[Vers]:
    """Versurile corectate (câte unul pe rând), cu timpii potriviți pe cuvinte din transcrierea Whisper."""
    randuri = [r.strip() for r in text_corectat.splitlines() if r.strip()]
    transcrise = cuvinte_cu_timp(versuri_whisper)
    if not randuri or not transcrise:
        return []

    cuvinte_rand: list[tuple[int, str]] = []  # (rândul, cuvântul normalizat)
    for nr, rand in enumerate(randuri):
        cuvinte_rand += [(nr, normalizeaza(c)) for c in rand.split() if normalizeaza(c)]
    perechi = potriviri([c for _, c in cuvinte_rand], [c for c, _, _ in transcrise])

    timpi: list[tuple[float, float] | None] = [None] * len(randuri)
    for indice, (nr, _) in enumerate(cuvinte_rand):
        if indice in perechi:
            _, inceput, sfarsit = transcrise[perechi[indice]]
            curent = timpi[nr]
            timpi[nr] = (inceput, sfarsit) if curent is None else (min(curent[0], inceput), max(curent[1], sfarsit))
    return [Vers(de_la=round(a, 2), pana_la=round(b, 2), text=t) for t, (a, b) in zip(randuri, interpoleaza(timpi, transcrise), strict=True)]


def interpoleaza(timpi: list[tuple[float, float] | None], transcrise: list[tuple[str, float, float]]) -> list[tuple[float, float]]:
    """Versurile fără potrivire primesc un interval între vecinii lor potriviți."""
    inceput_piesa, sfarsit_piesa = transcrise[0][1], transcrise[-1][2]
    rezultat: list[tuple[float, float]] = []
    for i, t in enumerate(timpi):
        if t is not None:
            rezultat.append(t)
            continue
        inainte = next((timpi[k][1] for k in range(i - 1, -1, -1) if timpi[k]), inceput_piesa)
        dupa = next((timpi[k][0] for k in range(i + 1, len(timpi)) if timpi[k]), sfarsit_piesa)
        rezultat.append((inainte, max(dupa, inainte)))
    return rezultat
