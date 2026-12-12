from pathlib import Path

import pytest

from app.services.audio import EroareAudio, analizeaza_piesa
from tests.conftest import BPM_METRONOM, DURATA_METRONOM


def test_analiza_metronom(metronom_mp3: Path) -> None:
    analiza = analizeaza_piesa(metronom_mp3)

    assert analiza.durata == pytest.approx(DURATA_METRONOM, abs=0.2)
    assert analiza.bpm == pytest.approx(BPM_METRONOM, rel=0.05)
    asteptate = DURATA_METRONOM * BPM_METRONOM / 60
    assert len(analiza.beaturi) >= 0.9 * asteptate
    assert analiza.beaturi[0] < 1.5  # beat-urile din partea încetă nu se pierd
    assert analiza.beaturi == sorted(analiza.beaturi)


def test_energie_pe_jumatati_de_secunda(metronom_mp3: Path) -> None:
    analiza = analizeaza_piesa(metronom_mp3)

    assert analiza.pas_energie == 0.5
    assert len(analiza.energie) == pytest.approx(DURATA_METRONOM / 0.5, abs=1)
    assert max(analiza.energie) == pytest.approx(1.0)
    jumatate = len(analiza.energie) // 2
    assert sum(analiza.energie[jumatate:]) > 2 * sum(analiza.energie[:jumatate])


def test_fisier_care_nu_e_audio(tmp_path: Path) -> None:
    fals = tmp_path / "fals.mp3"
    fals.write_text("nu sunt muzica")
    with pytest.raises(EroareAudio):
        analizeaza_piesa(fals)
