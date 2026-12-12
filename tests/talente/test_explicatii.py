from typing import Any

from app.models.talente import BrandInput, ProfilBrand
from app.services.claude import EroareClaude
from app.services.talente.apel_claude import Termen
from app.services.talente.catalog import catalog
from app.services.talente.explicatii import explica
from app.services.talente.prompturi import REGULA_GDPR, REGULA_VIATA_PRIVATA
from app.services.talente.scorare import Criterii, Evaluare, evalueaza_talent
from tests.talente.conftest import (
    PROFIL_VALID,
    ClaudeFals,
    explicatii_pentru_toti,
)

BRAND = BrandInput(
    nume="VoltUp",
    produs="băutură energizantă pentru tineri",
    buget_eur=3000,
    public_tinta={"varsta_min": 18, "varsta_max": 25},
    platforme_dorite=["tiktok", "instagram"],
)
PROFIL = ProfilBrand(**PROFIL_VALID, generat_de="claude", site_citit=False)


def evaluari(*ids: str) -> list[Evaluare]:
    criterii = Criterii.din_brand(BRAND, PROFIL)
    talente = {t.id: t for t in catalog().talente}
    return [evalueaza_talent(criterii, talente[i]) for i in ids]


def concept(platforma: str = "tiktok") -> dict[str, Any]:
    return {"idee": "Provocare de dans", "format": "clip TikTok", "platforma": platforma, "livrabile": ["1 TikTok"]}


def test_un_singur_apel_cu_toate_talentele(claude_explicatii: ClaudeFals) -> None:
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]

    explicatii, generat = explica(BRAND, PROFIL, evaluari("killa-fonic", "noua-unspe", "the-motans"), Termen(90))

    assert generat == "claude"
    assert set(explicatii) == {"killa-fonic", "noua-unspe", "the-motans"}
    assert explicatii["killa-fonic"].concept_campanie.livrabile == ["1 Reel", "3 Stories"]
    assert len(claude_explicatii.apeluri) == 1


def test_promptul_are_regula_gdpr_si_doar_date_din_catalog(claude_explicatii: ClaudeFals) -> None:
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]

    explica(BRAND, PROFIL, evaluari("killa-fonic"), Termen(90))

    apel = claude_explicatii.apeluri[0]
    assert REGULA_GDPR in apel["sistem"]
    assert "Nu inventezi cifre" in apel["sistem"]
    mesaj = apel["mesaj"]
    assert '"valori_estimate"' in mesaj and '"scor_detaliat"' in mesaj
    for intern in ("are_piese_global", "linkuri", "url_profil_gtu", "nota_date"):
        assert intern not in mesaj


def test_fallback_din_sablon_cand_claude_pica(claude_explicatii: ClaudeFals) -> None:
    claude_explicatii.raspunsuri = [EroareClaude("timeout")]

    explicatii, generat = explica(BRAND, PROFIL, evaluari("killa-fonic"), Termen(90))

    assert generat == "fallback"
    killa = explicatii["killa-fonic"]
    assert killa.motiv.startswith("Valori comune: autenticitate, creativitate.")
    assert "Public estimat 18-24, care se suprapune cu ținta brandului (18-25)." in killa.motiv
    assert killa.concept_campanie.platforma == "instagram"  # dintre tiktok și instagram, unde are mai mulți urmăritori
    assert killa.concept_campanie.livrabile == ["1 Reel", "3 Stories"]


def test_talentele_lipsa_primesc_sablon(claude_explicatii: ClaudeFals) -> None:
    claude_explicatii.raspunsuri = [
        {"explicatii": [
            {"talent_id": "killa-fonic", "motiv": "De la Claude.", "concept_campanie": concept()},
            {"talent_id": "talent-inventat", "motiv": "Nu trebuie să apară.", "concept_campanie": concept()},
        ]}
    ]

    explicatii, generat = explica(BRAND, PROFIL, evaluari("killa-fonic", "the-motans"), Termen(90))

    assert generat == "fallback"
    assert explicatii["killa-fonic"].motiv == "De la Claude."
    assert explicatii["the-motans"].motiv  # din șablon
    assert "talent-inventat" not in explicatii


def test_platforma_pe_care_talentul_nu_e_se_corecteaza(claude_explicatii: ClaudeFals) -> None:
    claude_explicatii.raspunsuri = [
        {"explicatii": [{"talent_id": "corina-hendler", "motiv": "m", "concept_campanie": concept("youtube")}]}
    ]

    explicatii, _ = explica(BRAND, PROFIL, evaluari("corina-hendler"), Termen(90))

    assert explicatii["corina-hendler"].concept_campanie.platforma == "tiktok"  # Corina nu are YouTube


def test_fara_timp_nu_apeleaza_claude(claude_explicatii: ClaudeFals) -> None:
    explicatii, generat = explica(BRAND, PROFIL, evaluari("killa-fonic"), Termen(0))
    assert generat == "fallback" and "killa-fonic" in explicatii
    assert not claude_explicatii.apeluri


def test_fara_talente_nu_apeleaza_claude(claude_explicatii: ClaudeFals) -> None:
    assert explica(BRAND, PROFIL, [], Termen(90)) == ({}, "claude")
    assert not claude_explicatii.apeluri


def test_promptul_interzice_presupuneri_despre_viata_privata(claude_explicatii: ClaudeFals) -> None:
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]

    explica(BRAND, PROFIL, evaluari("corina-hendler"), Termen(90))

    sistem = claude_explicatii.apeluri[0]["sistem"]
    assert REGULA_VIATA_PRIVATA in sistem
    assert "(copii, partener, familie, sănătate, locuință)" in sistem
    assert "„ieșiri cu cei mici”" in sistem
    assert "DOAR din conținutul, tonul și publicul talentului din catalog" in sistem
