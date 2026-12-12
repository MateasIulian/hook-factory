from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import setari
from app.models.piesa import Cuvant, Vers
from app.services import piese, stocare, transcriere
from app.unelte import importa_piese


def test_cuvinte_distincte_ignora_repetitiile() -> None:
    assert transcriere.cuvinte_distincte(["A, ești ca un înger", "A, ești ca un înger", "Ești."]) == 5


def test_alege_varianta_mai_bogata(monkeypatch: pytest.MonkeyPatch, metronom_mp3: Path) -> None:
    def v(*texte: str) -> list[Vers]:
        return [Vers(de_la=i, pana_la=i + 1, text=x) for i, x in enumerate(texte)]

    variante = {"fara_vad": v("la la la", "la la la"), "vad_prag_mic": v("Viața e frumoasă", "e dulce și amară")}
    cuvinte = [Cuvant(text="Viața", de_la=0.0, pana_la=0.5, probabilitate=0.9),
               Cuvant(text="dulce", de_la=1.2, pana_la=1.6, probabilitate=0.4),
               Cuvant(text="inventat", de_la=7.0, pana_la=7.5, probabilitate=0.1)]  # în afara versurilor: dispare
    monkeypatch.setattr(transcriere, "_transcrie_mod", lambda semnal, optiuni: (variante[
        "fara_vad" if optiuni["vad_filter"] is False else "vad_prag_mic"], cuvinte))
    monkeypatch.setattr(transcriere, "fara_liniste", lambda versuri, semnal: versuri)

    versuri, pastrate = transcriere.transcrie_cu_cuvinte(metronom_mp3)
    assert transcriere.text_versuri(versuri) == "Viața e frumoasă\ne dulce și amară"
    assert versuri[1].de_la == 1
    assert [c.text for c in pastrate] == ["Viața", "dulce"] and pastrate[1].probabilitate == 0.4


def test_fara_versuri(monkeypatch: pytest.MonkeyPatch, metronom_mp3: Path) -> None:
    monkeypatch.setattr(transcriere, "_transcrie_mod", lambda semnal, optiuni: ([], []))
    with pytest.raises(transcriere.EroareTranscriere):
        transcriere.transcrie(metronom_mp3)


@pytest.fixture
def whisper_fals(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    apeluri: list[str] = []

    def transcrie(cale: Path) -> list[Vers]:
        apeluri.append(cale.name)
        return [Vers(de_la=1.0, pana_la=3.0, text="Rând transcris unu"), Vers(de_la=3.0, pana_la=5.5, text="Rând transcris doi")]

    def transcrie_cu_cuvinte(cale: Path) -> tuple[list[Vers], list[Cuvant]]:
        return transcrie(cale), [Cuvant(text="Rând", de_la=1.0, pana_la=1.4, probabilitate=0.95)]

    monkeypatch.setattr(piese, "transcrie", transcrie)
    monkeypatch.setattr(importa_piese, "transcrie_cu_cuvinte", transcrie_cu_cuvinte)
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


def test_timpii_versurilor_si_corecturile(metronom_mp3: Path, whisper_fals: list[str]) -> None:
    folder = setari().dir_piese
    (folder / "a-b.mp3").write_bytes(metronom_mp3.read_bytes())
    piesa_id = importa_piese.importa(sari=[])["a-b"]
    assert [v.de_la for v in stocare.citeste_versuri_timp(piesa_id)] == [1.0, 3.0]
    assert (folder / "a-b.timp.json").is_file()

    (folder / "a-b.txt").write_text("Rând corectat unu\nRând corectat doi\n")  # același număr de rânduri
    importa_piese.importa(sari=[])
    assert [(v.de_la, v.text) for v in stocare.citeste_versuri_timp(piesa_id)] == [
        (1.0, "Rând corectat unu"), (3.0, "Rând corectat doi")]

    (folder / "a-b.txt").write_text("Rând corectat unu, rând corectat doi\n")  # alt număr de rânduri: potrivire pe cuvinte
    importa_piese.importa(sari=[])
    versuri = stocare.citeste_versuri_timp(piesa_id)
    assert [(v.de_la, v.pana_la, v.text) for v in versuri] == [(1.0, 5.5, "Rând corectat unu, rând corectat doi")]


def test_versuri_din_cuvinte_rup_la_pauze() -> None:
    from types import SimpleNamespace as C

    cuvinte = [C(start=10.0, end=10.4, word=" Și"), C(start=10.5, end=11.0, word=" hop,"),
               C(start=11.1, end=11.6, word=" hop"), C(start=14.0, end=14.5, word=" Viața"), C(start=14.6, end=15.2, word=" merge")]

    versuri = transcriere.versuri_din_cuvinte(cuvinte)

    assert [(v.de_la, v.pana_la, v.text) for v in versuri] == [(10.0, 11.6, "Și hop, hop"), (14.0, 15.2, "Viața merge")]


def test_versurile_din_liniste_se_elimina() -> None:
    import numpy as np

    semnal = np.concatenate([np.sin(np.arange(16000 * 4) * 0.05), np.zeros(16000 * 4)]).astype(np.float32)
    versuri = [Vers(de_la=0.5, pana_la=3.0, text="vers cântat"), Vers(de_la=5.0, pana_la=7.5, text="Să vă mulțumim")]

    assert [v.text for v in transcriere.fara_liniste(versuri, semnal)] == ["vers cântat"]
