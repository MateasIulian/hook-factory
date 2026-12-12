from pathlib import Path

import pytest

from app.models.piesa import AnalizaAudio
from app.services import stocare


def test_creeaza_si_citeste_piesa(dir_piese_temporar: Path) -> None:
    piesa_id = stocare.creeaza_piesa(b"mp3", "Refren")
    analiza = AnalizaAudio(durata=10, bpm=120, beaturi=[0.5, 1.0], pas_energie=0.5, energie=[1.0])
    stocare.salveaza_analiza(piesa_id, analiza)

    assert piesa_id.startswith("p_") and len(piesa_id) == 10
    assert stocare.cale_audio(piesa_id).parent == dir_piese_temporar / piesa_id
    assert stocare.citeste_versuri(piesa_id) == "Refren"
    assert stocare.citeste_analiza(piesa_id) == analiza


def test_piesa_inexistenta() -> None:
    with pytest.raises(stocare.PiesaInexistenta):
        stocare.citeste_analiza("p_lipsa000")


def test_sterge_piesa(dir_piese_temporar: Path) -> None:
    piesa_id = stocare.creeaza_piesa(b"mp3", "Refren")
    stocare.sterge_piesa(piesa_id)
    assert not (dir_piese_temporar / piesa_id).exists()
