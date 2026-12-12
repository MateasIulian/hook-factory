"""Potrivirea textelor fără diacritice și fără majuscule (vocabulare, teme, interese)."""

import re
import unicodedata


def normalizeaza(text: str) -> str:
    """Fără diacritice și majuscule; `_` și `-` devin spații, spațiile multiple dispar."""
    descompus = unicodedata.normalize("NFKD", text)
    fara_diacritice = "".join(c for c in descompus if not unicodedata.combining(c))
    return " ".join(fara_diacritice.casefold().replace("_", " ").replace("-", " ").split())


def contine(text: str, termen: str) -> bool:
    """`termen` apare în `text` ca expresie întreagă (nu în interiorul altui cuvânt)."""
    cautat = normalizeaza(termen)
    if not cautat:
        return False
    return re.search(rf"(?<!\w){re.escape(cautat)}(?!\w)", normalizeaza(text)) is not None


def doar_permise(valori: list[str], permise: list[str]) -> list[str]:
    """Valorile care există în `permise` (scrise ca acolo), în ordine și fără dubluri."""
    canonice = {normalizeaza(p): p for p in permise}
    gasite = (canonice.get(normalizeaza(v)) for v in valori)
    return list(dict.fromkeys(g for g in gasite if g))
