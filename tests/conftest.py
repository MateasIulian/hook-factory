"""Fixture-uri comune: metronom sintetic mp3 și folder temporar pentru piese."""

import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import setari
from app.main import app

SR = 22050
BPM_METRONOM = 120
DURATA_METRONOM = 20.0


def genereaza_metronom(cale_wav: Path, bpm: int, durata: float) -> None:
    """Click-uri de 1 kHz pe fiecare beat; a doua jumătate e de 4 ori mai tare."""
    semnal = np.zeros(int(durata * SR), dtype=np.float32)
    t_click = np.arange(int(0.03 * SR)) / SR
    click = np.sin(2 * np.pi * 1000 * t_click) * np.exp(-t_click * 120)
    for t in np.arange(0, durata, 60 / bpm):
        start = int(t * SR)
        volum = 0.8 if t >= durata / 2 else 0.2
        bucata = semnal[start : start + click.size]
        bucata += (volum * click[: bucata.size]).astype(np.float32)
    sf.write(cale_wav, semnal, SR)


@pytest.fixture(scope="session")
def metronom_mp3(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("audio")
    wav, mp3 = folder / "metronom.wav", folder / "metronom.mp3"
    genereaza_metronom(wav, BPM_METRONOM, DURATA_METRONOM)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libmp3lame", str(mp3)],
        check=True,
    )
    return mp3


@pytest.fixture(autouse=True)
def fara_claude_la_brand_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    """Testele nu apelează Claude pentru brand safety: rămâne verdictul lexiconului."""
    from app.services import brand_safety
    from app.services.claude import EroareClaude

    def fals(versuri, candidati):
        raise EroareClaude("simulat în teste")

    monkeypatch.setattr(brand_safety, "verifica_in_context", fals)


@pytest.fixture(autouse=True)
def dir_piese_temporar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "piese"
    folder.mkdir()
    monkeypatch.setattr(setari(), "dir_piese", folder)
    return folder


CHEIE_TEST = "cheie-de-test"


@pytest.fixture(autouse=True)
def acces_de_test(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cheia de acces e cea de test; adresa publică și CORS din .env-ul real nu intră în teste."""
    monkeypatch.setattr(setari(), "hook_api_key", CHEIE_TEST)
    monkeypatch.setattr(setari(), "public_base_url", "")
    monkeypatch.setattr(setari(), "cors_origins", "")
    monkeypatch.setattr(setari(), "anthropic_api_key", SecretStr(""))  # testele nu ajung niciodată la API-ul real
    monkeypatch.setattr(setari(), "anthropic_fallbacks", False)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, headers={"X-API-Key": CHEIE_TEST})
