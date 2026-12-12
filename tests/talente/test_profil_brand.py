import functools
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.config import setari
from app.models.talente import BrandInput, ProfilClaude
from app.services import claude
from app.services.claude import EroareClaude
from app.services.talente import profil_brand
from app.services.talente.apel_claude import Termen
from app.services.talente.prompturi import REGULA_GDPR
from tests.talente.conftest import PROFIL_VALID, ClaudeFals

VOLTUP = BrandInput(
    nume="VoltUp",
    produs="băutură energizantă pentru tineri",
    buget_eur=3000,
    public_tinta={"varsta_min": 18, "varsta_max": 25, "descriere": "pasionați de gaming și sport"},
    platforme_dorite=["tiktok", "instagram"],
)


def test_raspuns_valid(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]

    profil = profil_brand.profileaza(VOLTUP)

    assert profil.generat_de == "claude"
    assert profil.site_citit is False
    assert profil.categorie_produs == "bauturi_energizante"
    apel = claude_profil.apeluri[0]
    assert REGULA_GDPR in apel["sistem"]
    assert "art. 9 GDPR" in apel["sistem"]
    assert "VoltUp" in apel["mesaj"] and "bauturi_energizante" in apel["mesaj"]  # vocabularul e în mesaj
    assert apel["optiuni"].model == "claude-sonnet-5-5" and apel["optiuni"].effort == "low"


def test_retry_cu_eroarea_apoi_succes(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [EroareClaude("Răspuns în afara schemei: categorie_produs"), PROFIL_VALID]

    profil = profil_brand.profileaza(VOLTUP)

    assert profil.generat_de == "claude"
    assert len(claude_profil.apeluri) == 2
    assert "Răspunsul tău anterior a fost respins: Răspuns în afara schemei" in claude_profil.apeluri[1]["mesaj"]


def test_fallback_dupa_doua_esecuri(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [EroareClaude("JSON invalid"), EroareClaude("tot invalid")]

    profil = profil_brand.profileaza(VOLTUP)

    assert len(claude_profil.apeluri) == 2
    assert profil.generat_de == "fallback"
    assert profil.categorie_produs == "altele"
    assert profil.valori == []
    # din public_tinta.descriere, doar din lista permisă („sport” e permis din catalogul de 38)
    assert profil.interese_public == ["gaming", "sport"]


def test_fara_timp_nu_apeleaza_claude(claude_profil: ClaudeFals) -> None:
    profil = profil_brand.profileaza(VOLTUP, Termen(secunde=0))
    assert profil.generat_de == "fallback"
    assert not claude_profil.apeluri


def test_json_invalid_prin_wrapperul_real(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prin `cere_structurat` real: stdout invalid, apoi o categorie în afara vocabularului, deci fallback."""
    monkeypatch.setattr(setari(), "claude_cli", "/cale/claude")
    iesiri = iter(
        [
            "nu e json",
            json.dumps({"subtype": "success", "is_error": False,
                        "structured_output": PROFIL_VALID | {"categorie_produs": "bauturi"}}),
        ]
    )

    def rulare(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout=next(iesiri), stderr="")

    monkeypatch.setattr(profil_brand, "cere_structurat", functools.partial(claude.cere_structurat, rulare=rulare))

    profil = profil_brand.profileaza(VOLTUP)

    assert profil.generat_de == "fallback"


def test_categorie_in_afara_vocabularului_pica_validarea() -> None:
    with pytest.raises(ValidationError, match="vocabular_categorii_brand"):
        ProfilClaude.model_validate(PROFIL_VALID | {"categorie_produs": "bauturi"})
    with pytest.raises(ValidationError, match="în afara vocabularului"):
        ProfilClaude.model_validate(PROFIL_VALID | {"valori": ["curaj"]})
    with pytest.raises(ValidationError):
        ProfilClaude.model_validate(PROFIL_VALID | {"valori": ["umor", "familie", "educatie", "comunitate"]})


def test_interesele_si_categoriile_necunoscute_se_filtreaza() -> None:
    profil = ProfilClaude.model_validate(
        PROFIL_VALID | {"interese_public": ["Hip-Hop", "astrologie"], "categorii_relevante": ["Beauty", "x"]}
    )
    assert profil.interese_public == ["hip-hop"]
    assert profil.categorii_relevante == ["beauty"]


def test_schema_trimisa_contine_vocabularele() -> None:
    schema = ProfilClaude.model_json_schema()
    assert len(schema["properties"]["categorie_produs"]["enum"]) == 23
    assert len(schema["properties"]["valori"]["items"]["enum"]) == 18
    assert schema["properties"]["valori"]["maxItems"] == 3
    assert schema["additionalProperties"] is False


def test_cache_dupa_datele_trimise_la_claude(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]

    profil_brand.profileaza(VOLTUP)
    profil_brand.profileaza(VOLTUP.model_copy(update={"buget_eur": 9000, "platforme_dorite": None}))

    assert len(claude_profil.apeluri) == 1


def test_fallback_nu_intra_in_cache(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [EroareClaude("a"), EroareClaude("b"), PROFIL_VALID]

    assert profil_brand.profileaza(VOLTUP).generat_de == "fallback"
    assert profil_brand.profileaza(VOLTUP).generat_de == "claude"


def test_valori_confirmate_inlocuiesc_valorile(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]
    brand = VOLTUP.model_copy(update={"valori_confirmate": ["sport_miscare", "comunitate"]})

    assert profil_brand.profileaza(brand).valori == ["sport_miscare", "comunitate"]


def test_valori_confirmate_in_afara_vocabularului_sunt_respinse() -> None:
    with pytest.raises(ValidationError):
        BrandInput(nume="X", produs="y", valori_confirmate=["curaj"])


def test_site_citit_intra_in_mesaj(claude_profil: ClaudeFals, monkeypatch: pytest.MonkeyPatch) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]
    monkeypatch.setattr(profil_brand, "citeste_site", lambda url: "Titlu: VoltUp, energie pentru sesiuni lungi")

    profil = profil_brand.profileaza(VOLTUP.model_copy(update={"site": "https://voltup.example"}))

    assert profil.site_citit is True
    assert "<site>\nTitlu: VoltUp" in claude_profil.apeluri[0]["mesaj"]


def test_site_necitit_merge_mai_departe(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]
    profil = profil_brand.profileaza(VOLTUP.model_copy(update={"site": "https://nu-exista.example"}))
    assert profil.site_citit is False
    assert profil.generat_de == "claude"


# --- Cache-ul persistent (v5.4) ---


def test_profilul_se_salveaza_in_fisier_si_supravietuieste_repornirii(
    claude_profil: ClaudeFals, cache_gol: Path
) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID]
    primul = profil_brand.profileaza(VOLTUP)

    salvate = json.loads(cache_gol.read_text("utf-8"))
    assert list(salvate) == [profil_brand.cheie_cache(VOLTUP)]
    # „repornire”: nimic în memorie, doar fișierul; Claude nu mai e chemat
    assert profil_brand.profileaza(VOLTUP) == primul
    assert len(claude_profil.apeluri) == 1


def test_reimprospateaza_ocoleste_si_suprascrie_cache_ul(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [PROFIL_VALID, PROFIL_VALID | {"rezumat": "Profil nou."}]
    profil_brand.profileaza(VOLTUP)

    nou = profil_brand.profileaza(VOLTUP, reimprospateaza=True)

    assert nou.rezumat == "Profil nou."
    assert profil_brand.profileaza(VOLTUP).rezumat == "Profil nou."  # cache-ul are acum profilul nou
    assert len(claude_profil.apeluri) == 2


def test_cache_ilizibil_e_ignorat(claude_profil: ClaudeFals, cache_gol: Path) -> None:
    cache_gol.write_text("{ nu e json", "utf-8")
    claude_profil.raspunsuri = [PROFIL_VALID]
    assert profil_brand.profileaza(VOLTUP).generat_de == "claude"
    assert profil_brand.cheie_cache(VOLTUP) in json.loads(cache_gol.read_text("utf-8"))


def test_fallback_nu_se_scrie_in_fisier(claude_profil: ClaudeFals, cache_gol: Path) -> None:
    claude_profil.raspunsuri = [EroareClaude("a"), EroareClaude("b")]
    assert profil_brand.profileaza(VOLTUP).generat_de == "fallback"
    assert not cache_gol.exists()


def test_promptul_cere_categorii_tematice_si_evita_genericele() -> None:
    from app.services.talente.prompturi import CERINTE_PROFIL

    for exemplu in ("„Cooking” pentru mâncare și cafenele", "„Sport” pentru fitness și băuturi energizante",
                    "„Beauty & Fashion” pentru cosmetice", "„Travel” pentru turism și"):
        assert exemplu in CERINTE_PROFIL
    assert "Evită categoriile generice" in CERINTE_PROFIL
    for generica in ("TikTok", "Content Creators", "Vloggers", "Celebrities"):
        assert generica in CERINTE_PROFIL


# --- Temele de domeniu (v5.9) ---


def test_schema_cere_teme_de_domeniu_din_lista_permisa() -> None:
    schema = ProfilClaude.model_json_schema()
    camp = schema["properties"]["teme_domeniu"]
    assert "teme_domeniu" in schema["required"]
    assert camp["minItems"] == 1 and camp["maxItems"] == 2
    assert {"Cooking", "food_review", "Sport"} <= set(camp["items"]["enum"])


def test_temele_de_domeniu_necunoscute_se_filtreaza() -> None:
    profil = ProfilClaude.model_validate(PROFIL_VALID | {"teme_domeniu": ["Cooking", "tema_inventata"]})
    assert profil.teme_domeniu == ["Cooking"]


def test_profilul_vechi_fara_teme_de_domeniu_se_incarca() -> None:
    from app.models.talente import ProfilBrand

    vechi = ProfilBrand.model_validate(PROFIL_VALID | {"generat_de": "claude", "site_citit": False})
    assert vechi.teme_domeniu == []


def test_profilul_de_rezerva_nu_are_teme_de_domeniu(claude_profil: ClaudeFals) -> None:
    claude_profil.raspunsuri = [EroareClaude("x"), EroareClaude("y")]
    assert profil_brand.profileaza(VOLTUP).teme_domeniu == []  # scorarea folosește primele două teme


def test_promptul_cere_temele_de_domeniu() -> None:
    from app.services.talente.prompturi import CERINTE_PROFIL

    assert "`teme_domeniu`: 1–2 categorii tematice care descriu DOMENIUL produsului" in CERINTE_PROFIL
    assert "„Cooking” și „food_review” pentru o cafenea" in CERINTE_PROFIL
