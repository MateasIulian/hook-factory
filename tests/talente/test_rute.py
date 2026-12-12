from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.services.claude import EroareClaude
from app.services.talente.catalog import catalog
from tests.talente.conftest import (
    PROFIL_VALID,
    ClaudeFals,
    explicatii_pentru_toti,
)

VOLTUP: dict[str, Any] = {
    "nume": "VoltUp",
    "produs": "băutură energizantă pentru tineri",
    "buget_eur": 3000,
    "public_tinta": {"varsta_min": 18, "varsta_max": 25},
    "platforme_dorite": ["tiktok", "instagram"],
}
CHEI_RECOMANDARE = {
    "talent_id", "nume", "nivel", "scor", "scor_detaliat", "componente_neutre", "valori_comune", "public",
    "motiv", "concept_campanie", "plaja_pret", "in_buget", "riscuri", "reach",
    "calitate_potrivire", "motiv_calitate",  # v5.9
}


def test_get_talente(client: TestClient) -> None:
    raspuns = client.get("/talente")
    assert raspuns.status_code == 200
    talente = raspuns.json()["talente"]
    assert len(talente) == 38
    assert set(talente[0]) == {"id", "nume", "tip", "nivel", "platforma_principala", "valori", "categorii", "tip_continut"}
    assert set(talente[0]["platforma_principala"]) == {"platforma", "urmaritori", "sursa"}
    assert "_meta" not in raspuns.text and "are_piese_global" not in raspuns.text


def test_forma_raspunsului(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    raspuns = client.post("/potrivire-talente", json=VOLTUP)

    assert raspuns.status_code == 200
    corp = raspuns.json()
    assert set(corp) == {"profil_brand", "recomandari", "excluse", "generat_de", "durata_ms", "nota_catalog"}
    assert corp["generat_de"] == "claude"
    assert corp["profil_brand"]["generat_de"] == "claude" and corp["profil_brand"]["site_citit"] is False
    assert isinstance(corp["durata_ms"], int)
    assert len(corp["recomandari"]) == 3
    for rec in corp["recomandari"]:
        assert set(rec) == CHEI_RECOMANDARE
        assert 0 <= rec["scor"] <= 100
        assert set(rec["scor_detaliat"]) == {"valori", "public", "nisa", "buget", "platforme", "modificator_atentie"}
        assert all(v["estimat"] is True for v in rec["valori_comune"])
        assert rec["public"]["estimat"] is True and rec["public"]["brand"] == "18-25"
        assert rec["plaja_pret"]["eticheta"] == "Estimare orientativă de piață pe nivel, nu tarif GTU."
        assert set(rec["concept_campanie"]) == {"idee", "format", "platforma", "livrabile"}
        assert rec["motiv"] == f"Motiv pentru {rec['talent_id']}."
        for risc in rec["riscuri"]:
            assert set(risc) == {"tip", "mesaj", "brand_existent", "categorie"}
    scoruri = [r["scor"] for r in corp["recomandari"]]
    assert scoruri == sorted(scoruri, reverse=True)


def test_claude_pica_raspunsul_vine_tot_cu_200(
    client: TestClient, claude_profil: ClaudeFals, claude_explicatii: ClaudeFals
) -> None:
    claude_profil.raspunsuri = [EroareClaude("a"), EroareClaude("b")]
    claude_explicatii.raspunsuri = [EroareClaude("c")]

    raspuns = client.post("/potrivire-talente", json=VOLTUP)

    assert raspuns.status_code == 200
    corp = raspuns.json()
    assert corp["generat_de"] == "fallback"
    assert corp["profil_brand"]["generat_de"] == "fallback"
    assert corp["profil_brand"]["categorie_produs"] == "altele"
    assert len(corp["recomandari"]) == 3
    assert all(r["motiv"] and r["concept_campanie"]["livrabile"] for r in corp["recomandari"])


def test_explicatiile_pica_profilul_nu(client: TestClient, claude_profil: ClaudeFals, claude_explicatii: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]
    claude_explicatii.raspunsuri = [EroareClaude("timeout")]

    corp = client.post("/potrivire-talente", json=VOLTUP).json()

    assert corp["generat_de"] == "fallback"
    assert corp["profil_brand"]["generat_de"] == "claude"


def test_fara_platforme_dorite_componenta_e_neutra(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    glow_lab = {"nume": "Glow Lab", "produs": "machiaj și skincare accesibil", "buget_eur": 2500,
                "public_tinta": {"varsta_min": 18, "varsta_max": 28}}

    corp = client.post("/potrivire-talente", json=glow_lab).json()

    for rec in corp["recomandari"]:
        assert "platforme" in rec["componente_neutre"]
        assert rec["scor_detaliat"]["platforme"] == 0.5


def test_limita(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    assert len(client.post("/potrivire-talente", json=VOLTUP | {"limita": 5}).json()["recomandari"]) == 5


@pytest.mark.parametrize(
    "gresit",
    [
        {"limita": 6},
        {"limita": 0},
        {"camp_necunoscut": 1},
        {"valori_confirmate": ["curaj"]},
        {"platforme_dorite": ["myspace"]},
        {"buget_eur": -1},
        {"public_tinta": {"varsta_min": 30, "varsta_max": 18}},
        {"produs": ""},
    ],
)
def test_cereri_invalide_dau_422(client: TestClient, gresit: dict[str, Any]) -> None:
    assert client.post("/potrivire-talente", json=VOLTUP | gresit).status_code == 422


def test_top_cu_buget_mic_are_un_talent_in_buget(client: TestClient, claude_explicatii: ClaudeFals,
                                                 claude_profil: ClaudeFals) -> None:
    # profil care favorizează talentele mega (distracție, eleganță, ambiție), dar bugetul e de 1.500 €
    claude_profil.raspunsuri = [PROFIL_VALID | {"valori": ["distractie", "eleganta_premium", "ambitie_succes"],
                                                "ton": ["energic", "premium"], "categorie_produs": "fintech_banking"}]
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]
    cont_zero = {"nume": "Cont Zero", "produs": "aplicație de bugetare și cont bancar pentru studenți",
                 "buget_eur": 1500, "public_tinta": {"varsta_min": 18, "varsta_max": 26},
                 "platforme_dorite": ["tiktok", "instagram"]}

    recomandari = client.post("/potrivire-talente", json=cont_zero).json()["recomandari"]

    assert any(r["in_buget"] for r in recomandari)
    assert all(r["plaja_pret"]["premium_la_cerere"] == (r["nivel"] == "mega") for r in recomandari)


# --- v5.2: reach, ordonare, /profil-brand ---


def test_reach_pe_fiecare_recomandare(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    corp = client.post("/potrivire-talente", json=VOLTUP | {"nr_livrabile": 5}).json()
    for rec in corp["recomandari"]:
        assert set(rec["reach"]) == {"platforma", "vizualizari_mediane", "nr_livrabile", "vizualizari_estimate",
                                     "cost_estimat_eur", "cpm_estimat_eur", "estimat", "nota",
                                     "afisare_principala"}
        assert rec["reach"]["nr_livrabile"] == 5 and rec["reach"]["estimat"] is True


def test_ordonare_dupa_rentabilitate(client: TestClient, claude_profil: ClaudeFals,
                                     claude_explicatii: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID | {
        "valori": ["accesibilitate", "educatie", "inovatie_tech"], "ton": ["educativ", "relaxat"],
        "categorie_produs": "fintech_banking", "categorii_relevante": ["tutoriale_educative", "clipuri_scurte"],
        "interese_public": ["social media", "cariera"],
    }]
    claude_explicatii.raspunsuri = [explicatii_pentru_toti, explicatii_pentru_toti]
    cont_zero = {"nume": "Cont Zero", "produs": "aplicație de bugetare pentru studenți", "buget_eur": 1500,
                 "public_tinta": {"varsta_min": 18, "varsta_max": 26}, "platforme_dorite": ["tiktok", "instagram"],
                 "limita": 5}

    def ordine(ordonare: str) -> list[tuple[str, int | None]]:
        corp = client.post("/potrivire-talente", json=cont_zero | {"ordonare": ordonare}).json()
        return [(r["talent_id"], r["reach"]["cpm_estimat_eur"]) for r in corp["recomandari"]]

    # catalogul de 38 (13.12): aceleași 5 talente, ordonate după scor, respectiv după CPM crescător
    assert ordine("potrivire") == [("profa-de-social-media", 457), ("ianca-simion", 528), ("killa-fonic", 8),
                                   ("noua-unspe", 13), ("trading-institutional", 96)]
    assert ordine("rentabilitate") == [("killa-fonic", 8), ("noua-unspe", 13), ("trading-institutional", 96),
                                       ("profa-de-social-media", 457), ("ianca-simion", 528)]


@pytest.mark.parametrize("gresit", [{"nr_livrabile": 0}, {"nr_livrabile": 51}, {"ordonare": "pret"}])
def test_campuri_v52_invalide_dau_422(client: TestClient, gresit: dict[str, Any]) -> None:
    assert client.post("/potrivire-talente", json=VOLTUP | gresit).status_code == 422


def test_profil_brand(client: TestClient, claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]

    raspuns = client.post("/profil-brand", json=VOLTUP)

    assert raspuns.status_code == 200
    profil = raspuns.json()
    assert set(profil) == {"valori", "ton", "interese_public", "categorii_relevante", "categorie_produs",
                           "teme_evitate", "rezumat", "generat_de", "site_citit", "teme_domeniu"}  # v5.9
    assert profil["valori"] == PROFIL_VALID["valori"] and profil["generat_de"] == "claude"


def test_profil_brand_si_potrivirea_folosesc_acelasi_cache(
    client: TestClient, claude_profil: ClaudeFals, claude_explicatii: ClaudeFals
) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]

    client.post("/profil-brand", json=VOLTUP)
    confirmat = VOLTUP | {"valori_confirmate": ["sport_miscare", "comunitate"], "limita": 3}
    corp = client.post("/potrivire-talente", json=confirmat).json()

    assert len(claude_profil.apeluri) == 1  # profilul nu se mai cere a doua oară
    assert corp["profil_brand"]["valori"] == ["sport_miscare", "comunitate"]


def test_profil_brand_fallback_si_validare(client: TestClient, claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [EroareClaude("a"), EroareClaude("b")]
    assert client.post("/profil-brand", json=VOLTUP).json()["generat_de"] == "fallback"
    assert client.post("/profil-brand", json=VOLTUP | {"limita": 3}).status_code == 422  # doar BrandInput


def test_get_vocabular(client: TestClient) -> None:
    raspuns = client.get("/vocabular")
    assert raspuns.status_code == 200
    corp = raspuns.json()
    assert set(corp) == {"valori", "tonuri", "categorii_brand"}
    assert (len(corp["valori"]), len(corp["tonuri"]), len(corp["categorii_brand"])) == (18, 7, 23)
    assert "bauturi_energizante" in corp["categorii_brand"]


def test_reimprospateaza_pe_rute(client: TestClient, claude_profil: ClaudeFals, claude_explicatii: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID, PROFIL_VALID, PROFIL_VALID]
    claude_explicatii.raspunsuri = [explicatii_pentru_toti, explicatii_pentru_toti]

    client.post("/profil-brand", json=VOLTUP)
    client.post("/potrivire-talente", json=VOLTUP)  # din cache
    assert len(claude_profil.apeluri) == 1
    client.post("/profil-brand", json=VOLTUP | {"reimprospateaza": True})
    client.post("/potrivire-talente", json=VOLTUP | {"reimprospateaza": True})
    assert len(claude_profil.apeluri) == 3


def test_reach_ca_nota_cand_tiktok_nu_e_dorit(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    corp = client.post("/potrivire-talente", json=VOLTUP | {"platforme_dorite": ["facebook", "instagram"]}).json()
    assert all(r["reach"]["afisare_principala"] is False for r in corp["recomandari"])


def test_a_doua_potrivire_vine_toata_din_cache(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    claude_profil, claude_explicatii = claude_ok

    prima = client.post("/potrivire-talente", json=VOLTUP).json()
    a_doua = client.post("/potrivire-talente", json=VOLTUP).json()

    assert a_doua["recomandari"] == prima["recomandari"]  # același text, aceleași scoruri
    assert a_doua["generat_de"] == "claude"
    assert (len(claude_profil.apeluri), len(claude_explicatii.apeluri)) == (1, 1)


# --- Calitatea potrivirii (v5.9) ---


def test_calitatea_si_nota_cand_exista_o_potrivire_buna(client: TestClient, claude_ok: tuple[ClaudeFals, ClaudeFals]) -> None:
    corp = client.post("/potrivire-talente", json=VOLTUP).json()

    primul = corp["recomandari"][0]
    assert primul["calitate_potrivire"] == "buna" and primul["motiv_calitate"].startswith("Potrivire bună")
    assert corp["nota_catalog"] is None
    for rec in corp["recomandari"]:
        asteptat = "buna" if rec["scor"] >= 60 else "partiala" if rec["scor"] >= 45 else "slaba"
        assert rec["calitate_potrivire"] == asteptat


def test_fara_nisa_comuna_scorul_e_plafonat_si_nota_e_cinstita(
    client: TestClient, claude_profil: ClaudeFals, claude_explicatii: ClaudeFals
) -> None:
    claude_profil.raspunsuri = [{**PROFIL_VALID, "categorii_relevante": ["TikTok", "Cooking"]}]
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]

    corp = client.post("/potrivire-talente", json=VOLTUP).json()

    cu_cooking = {t.id for t in catalog().talente if "Cooking" in t.categorii_gtu}  # ex. Chef Malai
    for rec in corp["recomandari"]:
        if rec["talent_id"] not in cu_cooking:
            assert rec["scor"] <= 44 and rec["calitate_potrivire"] == "slaba"
            assert rec["motiv_calitate"].startswith("Nișă îndepărtată: nicio temă de domeniu a brandului (gătit)")
        assert rec["motiv"] == f"Motiv pentru {rec['talent_id']}."  # alternativele își păstrează motivul
    if all(rec["calitate_potrivire"] != "buna" for rec in corp["recomandari"]):
        assert corp["nota_catalog"] == "Catalogul demo nu are încă un talent foarte potrivit pentru acest brand."


def test_pragul_foloseste_temele_de_domeniu_din_profil(
    client: TestClient, claude_profil: ClaudeFals, claude_explicatii: ClaudeFals
) -> None:
    claude_profil.raspunsuri = [{**PROFIL_VALID, "teme_domeniu": ["Cooking"]}]  # categorii: muzică; domeniu: gătit
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]

    corp = client.post("/potrivire-talente", json=VOLTUP).json()

    assert corp["profil_brand"]["teme_domeniu"] == ["Cooking"]
    cu_cooking = {t.id for t in catalog().talente if "Cooking" in t.categorii_gtu}
    for rec in corp["recomandari"]:
        if rec["talent_id"] not in cu_cooking:  # muzicienii au temele brandului, dar nu domeniul
            assert rec["scor"] <= 44 and rec["motiv_calitate"].startswith("Nișă îndepărtată: nicio temă de domeniu")
