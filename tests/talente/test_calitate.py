"""Calitatea potrivirii (v5.9): eticheta pe scorul final, motivul ei și nota catalogului."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from app.services.talente import config as c
from app.services.talente.calitate import (
    calitate_potrivire,
    motiv_calitate,
    nota_catalog,
)
from app.services.talente.scorare import evalueaza_talent
from tests.talente.test_scorare import BAZA, TROTINETE, talent


@pytest.mark.parametrize(
    ("scor", "calitate"),
    [(100, "buna"), (60, "buna"), (59, "partiala"), (45, "partiala"), (44, "slaba"), (0, "slaba")],
)
def test_pragurile_de_calitate(scor: int, calitate: str) -> None:
    assert calitate_potrivire(scor) == calitate


def test_motivul_spune_ca_nisa_e_indepartata() -> None:
    motiv = motiv_calitate(evalueaza_talent(TROTINETE, talent("profa-de-social-media")))
    assert motiv.startswith("Nișă îndepărtată: niciuna dintre temele brandului (viața de zi cu zi, călătorii) nu apare")
    assert f"cel mult {c.PLAFON_NISA}" in motiv


def test_motivul_numara_temele_comune_sub_prag() -> None:
    cinci = replace(TROTINETE, categorii=("travel", "Cooking", "Sport", "Parenting & Family", "Comedians"))
    assert "doar 1 din 5 teme ale brandului" in motiv_calitate(evalueaza_talent(cinci, talent("corina-hendler")))


def test_motivul_potrivirii_bune_numeste_temele_comune() -> None:
    evaluare = evalueaza_talent(BAZA, talent("killa-fonic"))
    assert calitate_potrivire(round(evaluare.scor)) == "buna"
    assert motiv_calitate(evaluare) == f"Potrivire bună (scor {round(evaluare.scor)}): teme comune cu brandul: videoclipuri muzicale."


def test_motivul_potrivirii_partiale_numeste_componentele_slabe() -> None:
    evaluare = evalueaza_talent(TROTINETE, talent("corina-hendler"))
    assert calitate_potrivire(round(evaluare.scor)) == "partiala"
    assert motiv_calitate(evaluare) == f"Potrivire parțială (scor {round(evaluare.scor)}): puține valori comune."


@pytest.mark.parametrize(
    ("calitati", "nota"),
    [(["partiala", "slaba"], c.NOTA_CATALOG), (["slaba", "buna"], None), ([], c.NOTA_CATALOG)],
)
def test_nota_catalogului_doar_cand_nicio_recomandare_nu_e_buna(calitati: list[str], nota: str | None) -> None:
    assert nota_catalog([SimpleNamespace(calitate_potrivire=x) for x in calitati]) == nota


def test_temele_apar_o_singura_data_cu_denumiri_pentru_oameni() -> None:
    multe = replace(TROTINETE, categorii=("Travel", "travel", "Cooking", "Sport", "Parenting & Family", "Comedians",
                                          "Actors", "film", "podcast"))
    motiv = motiv_calitate(evalueaza_talent(multe, talent("corina-hendler")))
    assert motiv.startswith("Nișă îndepărtată: doar 1 din 8 teme ale brandului (călătorii, gătit, sport, familie și parenting,")
    assert motiv.count("călătorii") == 1 and "_" not in motiv
