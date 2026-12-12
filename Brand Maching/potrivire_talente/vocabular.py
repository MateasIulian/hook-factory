"""Vocabularul potrivirii: sursa unică e catalogul.

Valorile, tonul, categoriile de brand și nivelurile vin din `_meta`;
interesele și categoriile de nișă permise sunt cele care apar la talente.
"""

from potrivire_talente.catalog import catalog
from potrivire_talente.modele import IntervalNivel


def valori() -> list[str]:
    return catalog().meta.vocabular_valori


def tonuri() -> list[str]:
    return catalog().meta.vocabular_ton


def categorii_brand() -> list[str]:
    return catalog().meta.vocabular_categorii_brand


def niveluri() -> dict[str, IntervalNivel]:
    return dict(catalog().meta.niveluri)


def interese() -> list[str]:
    """Toate interesele de public din catalog, în ordinea primei apariții."""
    return list(dict.fromkeys(i for t in catalog().talente for i in t.public_estimat.interese))


def categorii_nisa() -> list[str]:
    """Categoriile GTU și tipurile de conținut din catalog, în ordinea primei apariții."""
    return list(dict.fromkeys(c for t in catalog().talente for c in [*t.categorii_gtu, *t.tip_continut]))
