from typing import get_args

import pytest

from app.models.idei import Brand, CandidatFragment, Format
from app.models.piesa import Vers
from app.services.prompturi import RETETE, SISTEM, construieste_mesaj

CANDIDATI = [
    CandidatFragment(start=60.0, final=80.0, energie_medie=0.95, moment_cheie=7.5),
    CandidatFragment(start=100.0, final=120.0, energie_medie=0.8, moment_cheie=3.0),
]


def test_fiecare_format_are_reteta() -> None:
    assert set(RETETE) == set(get_args(Format))


VERSURI = [[Vers(de_la=7.4, pana_la=10.3, text="Am să țin minte")], []]


def mesaj(format: str = "mini_film", brand: Brand | None = None, titlu: str = "Sună-mă", concept: str | None = None) -> str:
    return construieste_mesaj(
        versuri="Refren de test", titlu=titlu, candidati=CANDIDATI, versuri_candidati=VERSURI, durata_piesa=200.0,
        durata=20, format=format, brand=brand, max_planuri=6, concept=concept,
    )


def test_reguli_comune_in_sistem() -> None:
    for regula in (
        "ANALIZA PIESEI", "ton_poveste", "HOOK vizual în primele 2–3 secunde", "RĂSTURNARE", "FINAL memorabil",
        "18–30 de ani", "european", "versurile reale", "momentul-cheie", "Nu râdem niciodată",
        "`miscare`", "`planuri`", "2–3 tăieturi", "numărul maxim de planuri", "`vers_cheie`",
        "Legătura versuri–imagine", "AUTOVERIFICARE", "aș da share", "rescrisa", "NU le copia",
        "Biletul expirat", "Jaf de vară", "slow-motion DOAR pe planul momentului-cheie",
    ):
        assert regula in SISTEM, regula


@pytest.mark.parametrize("format", get_args(Format))
def test_mesaj_pentru_fiecare_format(format: str) -> None:
    text = mesaj(format)

    assert RETETE[format] in text
    assert all(RETETE[alt] not in text for alt in RETETE if alt != format)
    assert "Piesa: „Sună-mă”. Durata clipului: 20 secunde." in text
    if format == "ugc":  # o singură filmare continuă
        assert "Exact 1 plan: o singură filmare continuă, fără tăieturi." in text
    elif format in ("mini_film", "teaser_film"):  # fără repetiții: planurile acoperă singure clipul
        assert "Între 5 și 6 planuri, fiecare într-o singură tăietură de cel mult 5 secunde." in text
    else:
        assert "Maximum 6 planuri; nicio tăietură mai lungă de 5 secunde." in text
    assert "1. 60.0–80.0 s (30%–40% din piesă), energie 0.95, momentul-cheie de energie la 7.5 s" in text
    assert "    7.4– 10.3 s  Am să țin minte" in text and "(instrumental, fără versuri)" in text
    assert "<versuri>\nRefren de test\n</versuri>" in text
    assert "exact 3 idei" in text and "Brand partener" not in text


def test_mesaj_concept() -> None:
    text = mesaj(concept="Biletul expirat: Mara rupe biletul pe refren.")
    assert "O SINGURĂ idee" in text and "Biletul expirat" in text and "exact 3 idei" not in text


def test_teaser_cere_titlul_la_final() -> None:
    assert "EXACT titlul piesei" in RETETE["teaser_film"]


def test_mesaj_cu_brand() -> None:
    brand = Brand(nume="Fresh Cola", descriere="răcoritoare la doză")
    text = mesaj("pov", brand, titlu="")

    assert "Brand partener: Fresh Cola. răcoritoare la doză" in text
    assert "Nu e reclamă" in text
    assert "Piesa: „fără titlu”" in text



def test_indicatiile_de_regie_ajung_in_mesaj() -> None:
    from app.models.idei import CandidatFragment
    from app.services.prompturi import construieste_mesaj

    text = construieste_mesaj(
        versuri="v", titlu="T", candidati=[CandidatFragment(start=0, final=10, energie_medie=0.5, moment_cheie=2)],
        versuri_candidati=[[]], durata_piesa=100, durata=10, format="ugc", brand=None, max_planuri=1,
        indicatii="Fără trenuri, gări sau ploaie.",
    )
    assert "<indicatii>\nFără trenuri, gări sau ploaie.\n</indicatii>" in text
