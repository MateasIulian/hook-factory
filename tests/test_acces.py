"""Accesul din rețea: cheia pe rutele care cheltuie credite, URL-urile complete și CORS."""

import pytest
from fastapi.testclient import TestClient

from app.api.acces import origini_cors, url_complet
from app.config import setari
from app.main import app, creeaza_aplicatia
from app.models.job import Job
from app.services import joburi
from tests.conftest import CHEIE_TEST


@pytest.fixture
def fara_cheie() -> TestClient:
    return TestClient(app)


@pytest.mark.parametrize("antet", [{}, {"X-API-Key": "gresita"}, {"X-API-Key": ""}])
def test_genereaza_fara_cheie_buna_da_401(fara_cheie: TestClient, antet: dict) -> None:
    raspuns = fara_cheie.post("/genereaza", json={"idee_id": "i_lipsa"}, headers=antet)
    assert raspuns.status_code == 401
    assert "X-API-Key" in raspuns.json()["detail"]


def test_genereaza_cu_cheia_trece_de_acces(fara_cheie: TestClient) -> None:
    raspuns = fara_cheie.post("/genereaza", json={"idee_id": "i_lipsa"}, headers={"X-API-Key": CHEIE_TEST})
    assert raspuns.status_code == 404  # a trecut de cheie; ideea nu există


def test_server_fara_cheie_configurata_inchide_generarea(fara_cheie: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setari(), "hook_api_key", "")
    raspuns = fara_cheie.post("/genereaza", json={"idee_id": "i_lipsa"}, headers={"X-API-Key": ""})
    assert raspuns.status_code == 503


def test_rutele_de_citire_raman_libere(fara_cheie: TestClient) -> None:
    assert fara_cheie.get("/").status_code == 200
    assert fara_cheie.get("/clipuri/j_lipsa").status_code == 404  # nu 401


def job_gata(job_id: str) -> Job:
    return Job(
        job=job_id, idee_id="i_x", stare="gata", progres=100, etapa="gata", credite_estimate=0, pornit_la=0.0,
        video=f"/output/{job_id}/clip.mp4", imagini=[f"/output/{job_id}/plan_01.jpg"],
    )


@pytest.mark.parametrize(
    ("baza_publica", "asteptat"),
    [("", "http://testserver"), ("http://172.20.10.8:8000/", "http://172.20.10.8:8000")],
)
def test_clipuri_intoarce_url_complete(
    fara_cheie: TestClient, monkeypatch: pytest.MonkeyPatch, baza_publica: str, asteptat: str
) -> None:
    monkeypatch.setattr(setari(), "public_base_url", baza_publica)
    monkeypatch.setattr(joburi, "citeste", job_gata)

    stare = fara_cheie.get("/clipuri/j_ab12").json()

    assert stare["video"] == "/output/j_ab12/clip.mp4"  # câmpurile vechi rămân relative
    assert stare["video_url"] == f"{asteptat}/output/j_ab12/clip.mp4"
    assert stare["imagini_url"] == [f"{asteptat}/output/j_ab12/plan_01.jpg"]


def test_clip_in_lucru_fara_video_url(fara_cheie: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(joburi, "citeste", lambda j: job_gata(j).model_copy(update={"video": None, "imagini": []}))
    stare = fara_cheie.get("/clipuri/j_ab12").json()
    assert stare["video_url"] is None and stare["imagini_url"] == []


def test_url_complet() -> None:
    assert url_complet("https://x.trycloudflare.com", "/output/j/clip.mp4") == "https://x.trycloudflare.com/output/j/clip.mp4"


def test_origini_cors(monkeypatch: pytest.MonkeyPatch) -> None:
    assert origini_cors() == ["*"]
    monkeypatch.setattr(setari(), "cors_origins", " http://172.20.10.5:8080/ , https://site.test ")
    assert origini_cors() == ["http://172.20.10.5:8080", "https://site.test"]


def test_cors_doar_pentru_site_ul_colegului(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setari(), "cors_origins", "http://172.20.10.5:8080")
    client = TestClient(creeaza_aplicatia())
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-api-key,content-type"}

    permis = client.options("/genereaza", headers={"Origin": "http://172.20.10.5:8080", **preflight})
    refuzat = client.options("/genereaza", headers={"Origin": "http://altcineva.test", **preflight})

    assert permis.headers["access-control-allow-origin"] == "http://172.20.10.5:8080"
    assert "x-api-key" in permis.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-origin" not in refuzat.headers
