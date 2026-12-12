import json
import logging
import threading
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.cereri import ActualizareCerere, BrandCerere, Cerere, CerereNoua
from app.services.talente import cereri, stocare_cereri
from tests.talente.conftest import ClaudeFals

BRAND: dict[str, Any] = {
    "nume": "VoltUp",
    "produs": "băutură energizantă pentru tineri",
    "buget_eur": 3000,
    "public_tinta": {"varsta_min": 18, "varsta_max": 25},
    "platforme_dorite": ["tiktok", "instagram"],
    "contact_email": "parteneriate@voltup.example",
}


def trimite(client: TestClient, talent_id: str = "killa-fonic", **brand: Any) -> dict[str, Any]:
    raspuns = client.post("/cereri", json={"brand": BRAND | brand, "talent_id": talent_id})
    assert raspuns.status_code == 201, raspuns.text
    return raspuns.json()


def schimba(client: TestClient, cerere_id: str, **campuri: Any) -> Any:
    return client.patch(f"/cereri/{cerere_id}", json=campuri)


# --- Fluxul complet ---


def test_flux_complet_creare_discutie_aprobare(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    potrivire = client.post("/potrivire-talente", json={k: v for k, v in BRAND.items() if k != "contact_email"}).json()
    recomandare = potrivire["recomandari"][0]

    creata = client.post("/cereri", json={
        "brand": BRAND, "talent_id": recomandare["talent_id"], "recomandare": recomandare,
        "rezumat_profil": potrivire["profil_brand"]["rezumat"],
    })
    assert creata.status_code == 201
    cerere = creata.json()
    assert cerere["id"].startswith("c_") and cerere["status"] == "noua"
    assert cerere["talent_nume"] == recomandare["nume"]
    assert cerere["recomandare"]["scor"] == recomandare["scor"]
    assert cerere["recomandare"]["concept_campanie"] == recomandare["concept_campanie"]
    assert cerere["recomandare"]["reach"] == recomandare["reach"]
    assert cerere["recomandare"]["rezumat_profil"] == potrivire["profil_brand"]["rezumat"]

    discutie = schimba(client, cerere["id"], status="in_discutie", nota_agentie="Propunem 2 Reels.")
    assert discutie.status_code == 200 and discutie.json()["status"] == "in_discutie"

    aprobata = schimba(client, cerere["id"], status="aprobata", pret_final_eur=2200)
    assert aprobata.status_code == 200
    final = client.get(f"/cereri/{cerere['id']}").json()
    assert final["status"] == "aprobata"
    assert final["pret_final_eur"] == 2200
    assert final["nota_agentie"] == "Propunem 2 Reels."  # câmpurile lipsă din PATCH rămân
    assert [h["status"] for h in final["istoric"]] == ["noua", "in_discutie", "aprobata"]


def test_lista_cea_mai_noua_prima_si_filtrul_de_status(client: TestClient) -> None:
    prima = trimite(client, "killa-fonic")
    a_doua = trimite(client, "the-motans")
    schimba(client, prima["id"], status="respinsa")

    toate = client.get("/cereri").json()["cereri"]
    assert [c["id"] for c in toate] == [a_doua["id"], prima["id"]]
    assert [c["id"] for c in client.get("/cereri", params={"status": "respinsa"}).json()["cereri"]] == [prima["id"]]
    assert client.get("/cereri", params={"status": "pierduta"}).status_code == 422


def test_alternativa_si_nota(client: TestClient) -> None:
    cerere = trimite(client, "inna")
    corp = schimba(client, cerere["id"], talent_alternativ_id="killa-fonic", nota_agentie="INNA e la cerere.").json()
    assert (corp["status"], corp["talent_alternativ_id"], corp["talent_alternativ_nume"]) == (
        "noua", "killa-fonic", "Killa Fonic"
    )
    assert len(corp["istoric"]) == 1  # fără schimbare de status, fără intrare nouă în istoric


# --- Tranziții și validări ---


@pytest.mark.parametrize(
    ("drum", "gresit"),
    [
        ([{"status": "aprobata", "pret_final_eur": 900}], {"status": "in_discutie"}),
        ([{"status": "aprobata", "pret_final_eur": 900}], {"nota_agentie": "încă o notă"}),
        ([{"status": "respinsa"}], {"status": "aprobata", "pret_final_eur": 900}),
        ([{"status": "in_discutie"}], {"status": "noua"}),
    ],
)
def test_tranzitii_invalide_dau_409(client: TestClient, drum: list[dict[str, Any]], gresit: dict[str, Any]) -> None:
    cerere = trimite(client)
    for pas in drum:
        assert schimba(client, cerere["id"], **pas).status_code == 200
    inainte = client.get(f"/cereri/{cerere['id']}").json()

    raspuns = schimba(client, cerere["id"], **gresit)

    assert raspuns.status_code == 409
    assert client.get(f"/cereri/{cerere['id']}").json() == inainte  # nimic scris


def test_aprobarea_cere_pret(client: TestClient) -> None:
    cerere = trimite(client)
    assert schimba(client, cerere["id"], status="aprobata").status_code == 422
    assert schimba(client, cerere["id"], pret_final_eur=1800).status_code == 200
    assert schimba(client, cerere["id"], status="aprobata").status_code == 200  # prețul dat înainte ajunge


def test_talent_inexistent_da_422(client: TestClient) -> None:
    raspuns = client.post("/cereri", json={"brand": BRAND, "talent_id": "talent-inventat"})
    assert raspuns.status_code == 422
    assert "nu există în catalog" in raspuns.json()["detail"]
    cerere = trimite(client)
    assert schimba(client, cerere["id"], talent_alternativ_id="talent-inventat").status_code == 422
    assert schimba(client, cerere["id"], talent_alternativ_id="killa-fonic").status_code == 422  # același talent


def test_recomandare_pentru_alt_talent_da_422(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    potrivire = client.post("/potrivire-talente", json={k: v for k, v in BRAND.items() if k != "contact_email"}).json()
    recomandare = potrivire["recomandari"][0]
    altul = next(t for t in ("the-motans", "micutzu") if t != recomandare["talent_id"])
    raspuns = client.post("/cereri", json={"brand": BRAND, "talent_id": altul, "recomandare": recomandare})
    assert raspuns.status_code == 422


@pytest.mark.parametrize("gresit", [{"contact_email": "nu-e-email"}, {"telefon": "0721000000"}])
def test_brand_invalid_da_422(client: TestClient, gresit: dict[str, Any]) -> None:
    assert client.post("/cereri", json={"brand": BRAND | gresit, "talent_id": "killa-fonic"}).status_code == 422


def test_cerere_inexistenta_da_404(client: TestClient) -> None:
    assert client.get("/cereri/c_lipsa").status_code == 404
    assert schimba(client, "c_lipsa", status="respinsa").status_code == 404


def test_emailul_nu_apare_in_loguri(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        cerere = trimite(client)
        schimba(client, cerere["id"], status="in_discutie")
    assert "voltup.example" not in caplog.text
    assert cerere["id"] in caplog.text


# --- Statistici ---


def test_statisticile(client: TestClient) -> None:
    killa_1 = trimite(client, "killa-fonic", buget_eur=3000)  # mid
    trimite(client, "killa-fonic", buget_eur=2000)  # rămâne nouă
    profa = trimite(client, "profa-de-social-media", buget_eur=1000)  # micro
    motans = trimite(client, "the-motans", buget_eur=None)  # macro, fără buget
    inna = trimite(client, "inna", buget_eur=9000)  # mega, aprobată cu alternativă mid

    schimba(client, killa_1["id"], status="aprobata", pret_final_eur=2000)
    schimba(client, profa["id"], status="aprobata", pret_final_eur=600)
    schimba(client, motans["id"], status="in_discutie")
    schimba(client, inna["id"], status="aprobata", pret_final_eur=2400, talent_alternativ_id="noua-unspe")

    stat = client.get("/cereri/statistici").json()

    assert stat["cereri_noi"] == 1
    assert stat["valoare_pipeline_eur"] == 2000  # cea nouă (2.000) + The Motans în discuție (fără buget)
    assert stat["cereri_pipeline_fara_buget"] == 1
    assert stat["top_talente_cerute"][0] == {"talent_id": "killa-fonic", "nume": "Killa Fonic", "cereri": 2}
    assert len(stat["top_talente_cerute"]) == 3
    pe_nivel = {p["nivel"]: p for p in stat["pret_real_vs_estimat"]}
    assert list(pe_nivel) == ["micro", "mid", "macro", "mega"]
    assert pe_nivel["mid"] == {"nivel": "mid", "cereri_aprobate": 2, "media_pret_aprobat_eur": 2200.0,
                               "mijloc_plaja_estimata_eur": 1900.0, "raport_real_estimat": 1.16}
    assert pe_nivel["micro"]["raport_real_estimat"] == pytest.approx(round(600 / 475, 2))
    assert pe_nivel["macro"] == {"nivel": "macro", "cereri_aprobate": 0, "media_pret_aprobat_eur": None,
                                 "mijloc_plaja_estimata_eur": 5500.0, "raport_real_estimat": None}
    assert pe_nivel["mega"]["mijloc_plaja_estimata_eur"] is None


def test_statistici_fara_cereri(client: TestClient) -> None:
    stat = client.get("/cereri/statistici").json()
    assert (stat["cereri_noi"], stat["valoare_pipeline_eur"], stat["top_talente_cerute"]) == (0, 0, [])


# --- Stocarea ---


def cerere_noua(talent_id: str = "killa-fonic") -> CerereNoua:
    return CerereNoua(brand=BrandCerere(**BRAND), talent_id=talent_id)


def test_doua_scrieri_consecutive_nu_pierd_cereri(cereri_temporare: Path) -> None:
    prima = cereri.creeaza(cerere_noua("killa-fonic"))
    a_doua = cereri.creeaza(cerere_noua("the-motans"))

    din_fisier = json.loads(cereri_temporare.read_text("utf-8"))
    assert {c["id"] for c in din_fisier} == {prima.id, a_doua.id}
    assert not list(cereri_temporare.parent.glob("*.tmp"))  # niciun fișier temporar rămas


def test_scrieri_in_paralel_nu_pierd_cereri(cereri_temporare: Path) -> None:
    fire = [threading.Thread(target=cereri.creeaza, args=(cerere_noua(),)) for _ in range(20)]
    for fir in fire:
        fir.start()
    for fir in fire:
        fir.join()
    assert len(stocare_cereri.citeste()) == 20


def test_o_schimbare_respinsa_nu_scrie_nimic(cereri_temporare: Path) -> None:
    cerere = cereri.creeaza(cerere_noua())
    inainte = cereri_temporare.read_bytes()
    with pytest.raises(cereri.DateInvalide):
        cereri.actualizeaza(cerere.id, ActualizareCerere(status="aprobata"))
    assert cereri_temporare.read_bytes() == inainte


def test_demo_si_resetarea(cereri_temporare: Path) -> None:
    assert stocare_cereri.reseteaza_din_demo() == 3
    demo = stocare_cereri.citeste()
    assert [c.status for c in demo] == ["noua", "in_discutie", "aprobata"]
    assert all(Cerere.model_validate(c.model_dump()) for c in demo)
    emailuri = [c.brand.contact_email for c in demo if c.brand.contact_email]
    assert emailuri and all(e.endswith(".example") for e in emailuri)  # date fictive
    assert cereri.statistici(demo).valoare_pipeline_eur == 8000  # VoltUp 3.000 + Casa Mica 5.000
