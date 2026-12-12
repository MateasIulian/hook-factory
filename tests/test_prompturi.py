from typing import get_args

import pytest

from app.models.idei import Brand, CandidatFragment, Format
from app.services.prompturi import RETETE, SISTEM, construieste_mesaj

CANDIDATI = [
    CandidatFragment(start=60.0, final=80.0, energie_medie=0.95, moment_cheie=7.5),
    CandidatFragment(start=100.0, final=120.0, energie_medie=0.8, moment_cheie=3.0),
]


def test_fiecare_format_are_reteta() -> None:
    assert set(RETETE) == set(get_args(Format))


def test_reguli_comune_in_sistem() -> None:
    for regula in (
        "HOOK în primele 2 secunde", "versurile reale", "momentul-cheie", "Nu râdem niciodată",
        "`miscare`", "`planuri`", "2–3 tăieturi", "numărul maxim de planuri",
    ):
        assert regula in SISTEM


@pytest.mark.parametrize("format", get_args(Format))
def test_mesaj_pentru_fiecare_format(format: str) -> None:
    mesaj = construieste_mesaj("Refren de test", "Sună-mă", CANDIDATI, 200.0, 20, format, None, 6)

    assert RETETE[format] in mesaj
    assert all(RETETE[alt] not in mesaj for alt in RETETE if alt != format)
    assert "Piesa: „Sună-mă”. Durata clipului: 20 secunde. Maximum 6 planuri." in mesaj
    assert "1. 60.0–80.0 s (30%–40% din piesă), energie 0.95, momentul-cheie la 7.5 s" in mesaj
    assert "<versuri>\nRefren de test\n</versuri>" in mesaj
    assert "Brand partener" not in mesaj


def test_teaser_cere_titlul_la_final() -> None:
    assert "EXACT titlul piesei" in RETETE["teaser_film"]


def test_mesaj_cu_brand() -> None:
    brand = Brand(nume="Fresh Cola", descriere="răcoritoare la doză")
    mesaj = construieste_mesaj("x", "", CANDIDATI, 200.0, 40, "pov", brand, 12)

    assert "Brand partener: Fresh Cola. răcoritoare la doză" in mesaj
    assert "Nu e reclamă" in mesaj
    assert "Piesa: „fără titlu”" in mesaj
