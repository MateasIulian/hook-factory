from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import setari
from app.services import stocare


def trimite(client: TestClient, nume: str, continut: bytes, versuri: str = "Refren"):
    return client.post(
        "/piesa",
        files={"fisier": (nume, continut, "audio/mpeg")},
        data={"versuri": versuri},
    )


def test_stare_server(client: TestClient) -> None:
    assert client.get("/").json()["stare"] == "ok"


def test_incarca_piesa_valida(client: TestClient, metronom_mp3: Path, dir_piese_temporar: Path) -> None:
    raspuns = trimite(client, "piesa.mp3", metronom_mp3.read_bytes(), "  Strofa\nRefren  ")

    assert raspuns.status_code == 200
    corp = raspuns.json()
    assert set(corp) == {"piesa_id", "titlu", "durata_piesa", "bpm"}
    assert corp["titlu"] == "piesa"  # implicit: numele fișierului
    assert corp["bpm"] == pytest.approx(120, rel=0.05)
    assert stocare.citeste_versuri(corp["piesa_id"]) == "Strofa\nRefren"
    assert stocare.citeste_analiza(corp["piesa_id"]).durata == corp["durata_piesa"]


@pytest.mark.parametrize(
    ("nume", "continut", "versuri", "mesaj"),
    [
        ("piesa.wav", b"x", "Refren", "mp3"),
        ("piesa.mp3", b"", "Refren", "gol"),
        ("piesa.mp3", b"nu sunt muzica", "Refren", "nu poate fi folosită"),
    ],
)
def test_cereri_invalide(
    client: TestClient, dir_piese_temporar: Path, nume: str, continut: bytes, versuri: str, mesaj: str
) -> None:
    raspuns = trimite(client, nume, continut, versuri)

    assert raspuns.status_code == 400
    assert mesaj in raspuns.json()["detail"]
    assert list(dir_piese_temporar.iterdir()) == []


def test_fisier_prea_mare(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setari(), "max_mb_piesa", 0)
    raspuns = trimite(client, "piesa.mp3", b"x")

    assert raspuns.status_code == 400
    assert "MB" in raspuns.json()["detail"]


def test_titlu_explicit(client: TestClient, metronom_mp3: Path) -> None:
    raspuns = client.post(
        "/piesa",
        files={"fisier": ("x.mp3", metronom_mp3.read_bytes(), "audio/mpeg")},
        data={"versuri": "Refren", "titlu": "  Sună-mă  "},
    )
    corp = raspuns.json()
    assert corp["titlu"] == "Sună-mă"
    assert stocare.citeste_titlu(corp["piesa_id"]) == "Sună-mă"
