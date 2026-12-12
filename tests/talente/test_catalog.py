import json
import re
from typing import Any

import pytest
from pydantic import ValidationError

from app.models.talente import Catalog, Talent
from app.services.talente import vocabular
from app.services.talente.catalog import CALE_CATALOG, catalog, catalog_public

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.IGNORECASE)
TELEFON = re.compile(r"\+40|07\d{8}")
RELIGIE = re.compile(
    r"\b(relig\w*|biseric\w*|credin[țt]\w*|dumnezeu|ortodox\w*|catolic\w*|isus|hristos|rug[aă]ciun\w*"
    r"|spiritualitate|church|faith|god)\b",
    re.IGNORECASE,
)


def date_brute() -> dict[str, Any]:
    return json.loads(CALE_CATALOG.read_text("utf-8"))


def talent_brut(talent_id: str = "noua-unspe") -> dict[str, Any]:
    return next(t for t in date_brute()["talente"] if t["id"] == talent_id)


def test_catalogul_are_38_de_talente() -> None:
    assert len(catalog().talente) == 38
    assert "povesti-din-bucuresti" not in {t.id for t in catalog().talente}  # conturile nu mai există (13.12)
    assert "38 de talente" in catalog().meta.descriere


def test_calitate_date_accepta_doar_valorile_cunoscute() -> None:
    assert {t.calitate_date for t in catalog().talente} == {"live_partial", "live_complet"}
    with pytest.raises(ValidationError):
        Talent.model_validate(talent_brut() | {"calitate_date": "ghicit"})


def test_vocabularul_din_meta() -> None:
    assert len(vocabular.valori()) == 18
    assert len(vocabular.tonuri()) == 7
    assert len(vocabular.categorii_brand()) == 23
    assert set(vocabular.niveluri()) == {"micro", "mid", "macro", "mega"}
    assert "trenduri TikTok" in vocabular.interese()
    assert {"Artists", "beauty"} <= set(vocabular.categorii_nisa())


def test_valorile_si_tonurile_sunt_in_vocabular() -> None:
    for talent in catalog().talente:
        assert {v.valoare for v in talent.valori} <= set(vocabular.valori()), talent.id
        assert set(talent.ton) <= set(vocabular.tonuri()), talent.id


def test_brandurile_vizibile_au_nume_si_categorie_din_vocabular() -> None:
    for talent in date_brute()["talente"]:
        for brand in talent["branduri_vizibile"]:
            assert set(brand) == {"nume", "categorie"}, talent["id"]
            assert brand["categorie"] in vocabular.categorii_brand(), talent["id"]


@pytest.mark.parametrize("valoare", [True, False, None])
def test_are_piese_global_accepta_true_false_null(valoare: bool | None) -> None:
    assert Talent.model_validate(talent_brut() | {"are_piese_global": valoare}).are_piese_global is valoare


def test_null_ramane_null_in_catalog() -> None:
    noua_unspe = next(t for t in catalog().talente if t.id == "noua-unspe")
    assert noua_unspe.are_piese_global is None
    assert next(t for t in catalog().talente if t.id == "carmen-fit").tiktok_rata_vizualizare is None  # fără TikTok


def test_gdpr_fara_emailuri_telefoane_sau_termeni_religiosi() -> None:
    text = json.dumps(date_brute()["talente"], ensure_ascii=False)
    assert not EMAIL.findall(text)
    assert not TELEFON.findall(text)
    assert not RELIGIE.findall(text)


def test_regexurile_gdpr_prind_ce_trebuie() -> None:
    assert EMAIL.search("scrie la contact@agentie.ro")
    assert not EMAIL.search("https://www.tiktok.com/@carlas.dreams")
    assert TELEFON.search("+40 721 000 000") and TELEFON.search("0721000000")
    assert RELIGIE.search("e o persoană credincioasă, merge la biserică")


def test_extra_forbid_respinge_camp_necunoscut() -> None:
    with pytest.raises(ValidationError):
        Talent.model_validate(talent_brut() | {"email": "x"})
    with pytest.raises(ValidationError):
        Catalog.model_validate(date_brute() | {"secret": 1})


def test_catalogul_respinge_valori_in_afara_vocabularului() -> None:
    date = date_brute()
    date["talente"][0]["valori"][0]["valoare"] = "valoare_inventata"
    with pytest.raises(ValidationError, match="valoare_inventata"):
        Catalog.model_validate(date)


def test_catalogul_public_fara_date_interne() -> None:
    public = catalog_public().model_dump()
    assert len(public["talente"]) == 38
    primul = public["talente"][0]
    assert set(primul) == {"id", "nume", "tip", "nivel", "platforma_principala", "valori", "categorii", "tip_continut"}
    assert all(v["estimat"] is True for v in primul["valori"])
    assert "_meta" not in json.dumps(public)
