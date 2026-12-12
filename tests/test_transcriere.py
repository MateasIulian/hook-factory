from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import setari
from app.services import piese, stocare, transcriere
from app.unelte import importa_piese


def test_cuvinte_distincte_ignora_repetitiile() -> None:
    assert transcriere.cuvinte_distincte(["A, ești ca un înger", "A, ești ca un înger", "Ești."]) == 5


def test_alege_varianta_mai_bogata(monkeypatch: pytest.MonkeyPatch, metronom_mp3: Path) -> None:
    variante = {"fara_vad": ["la la la", "la la la"], "vad_prag_mic": ["Viața e frumoasă", "e dulce și amară"]}
    monkeypatch.setattr(transcriere, "_transcrie_mod", lambda semnal, optiuni: variante[
        "fara_vad" if optiuni["vad_filter"] is False else "vad_prag_mic"])

    assert transcriere.transcrie(metronom_mp3) == "Viața e frumoasă\ne dulce și amară"


def test_fara_versuri(monkeypatch: pytest.MonkeyPatch, metronom_mp3: Path) -> None:
    monkeypatch.setattr(transcriere, "_transcrie_mod", lambda semnal, optiuni: [])
    with pytest.raises(transcriere.EroareTranscriere):
        transcriere.transcrie(metronom_mp3)


@pytest.fixture
def whisper_fals(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    apeluri: list[str] = []

    def transcrie(cale: Path) -> str:
        apeluri.append(cale.name)
        return "Rând transcris unu\nRând transcris doi"

    monkeypatch.setattr(piese, "transcrie", transcrie)
    monkeypatch.setattr(importa_piese, "transcrie", transcrie)
    return apeluri


def test_piesa_fara_versuri_se_transcrie(client: TestClient, metronom_mp3: Path, whisper_fals: list[str]) -> None:
    raspuns = client.post("/piesa", files={"fisier": ("x.mp3", metronom_mp3.read_bytes(), "audio/mpeg")})

    assert raspuns.status_code == 200
    assert stocare.citeste_versuri(raspuns.json()["piesa_id"]) == "Rând transcris unu\nRând transcris doi"
    assert whisper_fals == ["piesa.mp3"]


def test_piesa_cu_versuri_nu_se_transcrie(client: TestClient, metronom_mp3: Path, whisper_fals: list[str]) -> None:
    raspuns = client.post(
        "/piesa", files={"fisier": ("x.mp3", metronom_mp3.read_bytes(), "audio/mpeg")}, data={"versuri": "Refren"}
    )
    assert stocare.citeste_versuri(raspuns.json()["piesa_id"]) == "Refren"
    assert whisper_fals == []


def test_import_completeaza_txt_si_preia_corecturile(metronom_mp3: Path, whisper_fals: list[str]) -> None:
    folder = setari().dir_piese
    (folder / "artist-piesa.mp3").write_bytes(metronom_mp3.read_bytes())
    (folder / "artist-piesa.txt").write_text("")
    (folder / "de-sarit.mp3").write_bytes(b"x")

    piesa_id = importa_piese.importa(sari=["de-sarit"])["artist-piesa"]

    assert (folder / "artist-piesa.txt").read_text().startswith("Rând transcris unu")
    assert stocare.citeste_titlu(piesa_id) == "artist-piesa"

    (folder / "artist-piesa.txt").write_text("Versuri corectate")
    assert importa_piese.importa(sari=["de-sarit"])["artist-piesa"] == piesa_id  # aceeași piesă, fără reimport
    assert stocare.citeste_versuri(piesa_id) == "Versuri corectate"
    assert whisper_fals == ["artist-piesa.mp3"]  # a doua oară nu se mai transcrie
