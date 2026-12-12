import pytest

from app.models.piesa import Vers
from app.services.aliniere_versuri import aliniaza_versuri, normalizeaza

WHISPER = [
    Vers(de_la=180.0, pana_la=181.8, text="Mâinele-n sus, babolina"),
    Vers(de_la=182.7, pana_la=184.5, text="Îți cadu-i un șap cu clima"),
    Vers(de_la=187.8, pana_la=189.9, text="Vreau să-ți furi inima din prima"),
    Vers(de_la=190.5, pana_la=192.5, text="Jur că nu fug decât cu tine"),
]


def test_normalizeaza() -> None:
    assert normalizeaza("Mâinile,") == "mainile" and normalizeaza("—") == ""


def test_rand_cu_rand_corectat_si_unit() -> None:
    corectat = "Mâinile sus, bambolina\nÎți dau un shot cu lime\nVreau să-ți fur inima din prima, jur că nu fug decât cu tine"

    versuri = aliniaza_versuri(corectat, WHISPER)

    assert [v.text for v in versuri] == corectat.splitlines()
    assert versuri[0].de_la == pytest.approx(180.0) and versuri[0].pana_la == pytest.approx(181.8)
    assert versuri[2].de_la == pytest.approx(187.8) and versuri[2].pana_la == pytest.approx(192.5)  # două versuri unite


def test_vers_fara_potrivire_primeste_timpi_intre_vecini() -> None:
    versuri = aliniaza_versuri("Mâinile sus, bambolina\nxyz qwe\nJur că nu fug decât cu tine", WHISPER)

    assert versuri[1].de_la >= versuri[0].pana_la and versuri[1].pana_la <= versuri[2].de_la
    assert versuri[2].de_la == pytest.approx(190.5)
