from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.idei import RaspunsClaude
from app.services import idei as serviciu_idei
from app.services import stocare
from app.services.claude import EroareClaude
from tests.test_fragment import analiza_cu_refren


def idee_falsa(titlu: str) -> dict[str, Any]:
    return {
        "titlu": titlu,
        "rezumat": "rezumat",
        "personaj": "Ana, 22 de ani",
        "planuri": [
            {"descriere": "plan 1", "miscare": "zoom lent"},
            {"descriere": "plan 2", "miscare": "ea se întoarce"},
        ],
        "cadre": [
            {"de_la": 0, "pana_la": 4.8, "plan": 1},
            {"de_la": 4.8, "pana_la": 20, "plan": 2},
        ],
        "text_ecran": [{"de_la": 0.2, "pana_la": 3, "text": "POV: test"}],
    }


RASPUNS_FALS = RaspunsClaude.model_validate(
    {"candidat_ales": 1, "motiv_fragment": "intră refrenul", "idei": [idee_falsa(t) for t in "ABC"]}
)


@pytest.fixture
def piesa_id() -> str:
    piesa_id = stocare.creeaza_piesa(b"mp3", "Strofa\nRefren")
    stocare.salveaza_analiza(piesa_id, analiza_cu_refren())
    return piesa_id


@pytest.fixture
def mesaje(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Înlocuiește Claude cu un răspuns fals și reține mesajele trimise."""
    trimise: list[str] = []

    def cere(sistem: str, mesaj: str, schema: type) -> RaspunsClaude:
        trimise.append(mesaj)
        return RASPUNS_FALS

    monkeypatch.setattr(serviciu_idei, "cere_structurat", cere)
    return trimise


def test_idei_conform_contract(client: TestClient, piesa_id: str, mesaje: list[str]) -> None:
    raspuns = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "pov"})

    assert raspuns.status_code == 200
    corp = raspuns.json()
    assert set(corp) == {"piesa_id", "durata", "format", "fragment", "idei"}
    assert corp["format"] == "pov" and corp["durata"] == 20
    assert corp["fragment"]["motiv"] == "intră refrenul"
    assert corp["fragment"]["final"] - corp["fragment"]["start"] == pytest.approx(20)
    assert len(corp["idei"]) == 3
    idee = corp["idei"][0]
    assert set(idee) == {"idee_id", "titlu", "rezumat", "personaj", "planuri", "cadre", "text_ecran"}
    assert idee["idee_id"].startswith("i_")
    assert idee["cadre"][-1]["pana_la"] == 20
    assert "Format: POV" in mesaje[0]


def test_ideile_se_salveaza_pentru_genereaza(client: TestClient, piesa_id: str, mesaje: list[str]) -> None:
    brand = {"nume": "Fresh Cola", "descriere": "răcoritoare"}
    corp = client.post(
        "/idei", json={"piesa_id": piesa_id, "durata": 40, "format": "mini_film", "brand": brand}
    ).json()

    salvata = stocare.citeste_idee(corp["idei"][1]["idee_id"])
    assert salvata.piesa_id == piesa_id
    assert salvata.durata == 40 and salvata.format == "mini_film"
    assert salvata.brand is not None and salvata.brand.nume == "Fresh Cola"
    assert salvata.fragment.model_dump() == corp["fragment"]
    assert "Brand partener: Fresh Cola" in mesaje[0]


def test_candidat_invalid_ia_primul(
    client: TestClient, piesa_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    gresit = RASPUNS_FALS.model_copy(update={"candidat_ales": 7})
    monkeypatch.setattr(serviciu_idei, "cere_structurat", lambda *a: gresit)

    corp = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "pov"}).json()
    assert corp["fragment"]["start"] == pytest.approx(60.1, abs=0.3)


@pytest.mark.parametrize(
    "cerere",
    [
        {"durata": 30, "format": "pov"},
        {"durata": 20, "format": "vlog"},
        {"durata": 20},
        {"durata": 20, "format": "pov", "brand": {"nume": ""}},
    ],
)
def test_cereri_invalide(client: TestClient, piesa_id: str, mesaje: list[str], cerere: dict) -> None:
    assert client.post("/idei", json={"piesa_id": piesa_id, **cerere}).status_code == 422
    assert mesaje == []


def test_piesa_inexistenta(client: TestClient, mesaje: list[str]) -> None:
    raspuns = client.post("/idei", json={"piesa_id": "p_lipsa000", "durata": 20, "format": "pov"})
    assert raspuns.status_code == 404


def test_piesa_prea_scurta(client: TestClient, mesaje: list[str]) -> None:
    piesa_id = stocare.creeaza_piesa(b"mp3", "x")
    stocare.salveaza_analiza(piesa_id, analiza_cu_refren(durata=30, refren=(10, 20)))

    raspuns = client.post("/idei", json={"piesa_id": piesa_id, "durata": 60, "format": "pov"})
    assert raspuns.status_code == 400
    assert mesaje == []


@pytest.mark.parametrize(
    "eroare",
    [EroareClaude("timeout"), None],  # None: Claude trimite prea puține idei
)
def test_eroare_claude(
    client: TestClient, piesa_id: str, monkeypatch: pytest.MonkeyPatch, eroare: EroareClaude | None
) -> None:
    def cere(*args: Any) -> RaspunsClaude:
        if eroare:
            raise eroare
        return RASPUNS_FALS.model_copy(update={"idei": RASPUNS_FALS.idei[:1]})

    monkeypatch.setattr(serviciu_idei, "cere_structurat", cere)
    raspuns = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "pov"})
    assert raspuns.status_code == 502


def test_teaser_se_incheie_cu_titlul(client: TestClient, piesa_id: str, mesaje: list[str]) -> None:
    (stocare.dir_piesa(piesa_id) / stocare.FISIER_TITLU).write_text("Sună-mă", encoding="utf-8")

    corp = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "teaser_film"}).json()

    for idee in corp["idei"]:
        ultimul = max(idee["text_ecran"], key=lambda t: t["de_la"])
        assert ultimul["text"] == "Sună-mă" and ultimul["pana_la"] == 20
    assert "Piesa: „Sună-mă”" in mesaje[0] and "Format: TEASER" in mesaje[0]
    assert "moment_cheie" in corp["fragment"]


def test_cadrele_pastreaza_miscarea(client: TestClient, piesa_id: str, mesaje: list[str]) -> None:
    corp = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "mini_film"}).json()
    idee = corp["idei"][0]
    assert [p["miscare"] for p in idee["planuri"]] == ["zoom lent", "ea se întoarce"]
    assert [c["plan"] for c in idee["cadre"]] == [1, 2]


def test_fragment_ales_de_om(client: TestClient, piesa_id: str, mesaje: list[str]) -> None:
    stocare.salveaza_start_ales(piesa_id, 30.0)  # beat-urile sunt la x.1: începe pe 29.6 sau 30.1, nu după

    corp = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "mini_film"}).json()

    assert 29.0 <= corp["fragment"]["start"] <= 30.0
    assert corp["fragment"]["final"] - corp["fragment"]["start"] == pytest.approx(20)
    assert mesaje[0].count("s de la începutul clipului") == 1  # un singur candidat

    stocare.salveaza_start_ales(piesa_id, None)
    corp = client.post("/idei", json={"piesa_id": piesa_id, "durata": 20, "format": "mini_film"}).json()
    assert corp["fragment"]["start"] == pytest.approx(60.1, abs=0.3)  # înapoi la alegerea automată
