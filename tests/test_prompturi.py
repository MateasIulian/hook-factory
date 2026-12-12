from app.models.idei import Brand, CandidatFragment
from app.services.prompturi import RETETE, construieste_mesaj

CANDIDATI = [
    CandidatFragment(start=60.0, final=80.0, energie_medie=0.95),
    CandidatFragment(start=100.0, final=120.0, energie_medie=0.8),
]


def test_mesaj_cinematic_fara_brand() -> None:
    mesaj = construieste_mesaj("Refren de test", CANDIDATI, 200.0, 20, "cinematic", None)

    assert RETETE["cinematic"] in mesaj
    assert RETETE["ugc"] not in mesaj
    assert "1. 60.0–80.0 s (30%–40% din piesă), energie 0.95" in mesaj
    assert "Durata clipului: 20 secunde." in mesaj
    assert "<versuri>\nRefren de test\n</versuri>" in mesaj
    assert "Brand partener" not in mesaj


def test_mesaj_ugc_cu_brand() -> None:
    brand = Brand(nume="Fresh Cola", descriere="răcoritoare la doză")
    mesaj = construieste_mesaj("x", CANDIDATI, 200.0, 40, "ugc", brand)

    assert RETETE["ugc"] in mesaj
    assert "Brand partener: Fresh Cola. răcoritoare la doză" in mesaj
    assert "Nu e reclamă" in mesaj
