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
from tests.talente.test_scorare import BAZA, CAFENEA, TROTINETE, talent


@pytest.mark.parametrize(
    ("scor", "calitate"),
    [(100, "buna"), (60, "buna"), (59, "partiala"), (45, "partiala"), (44, "slaba"), (0, "slaba")],
)
def test_pragurile_de_calitate(scor: int, calitate: str) -> None:
    assert calitate_potrivire(scor) == calitate


def test_motivul_spune_ca_nisa_e_indepartata() -> None:
    motiv = motiv_calitate(evalueaza_talent(TROTINETE, talent("profa-de-social-media")))
    assert motiv.startswith("Nișă îndepărtată: nicio temă de domeniu a brandului (viața de zi cu zi, călătorii) nu apare")
    assert f"cel mult {c.PLAFON_NISA}" in motiv


def test_motivul_numeste_temele_secundare_comune() -> None:
    motiv = motiv_calitate(evalueaza_talent(CAFENEA, talent("iulian-leca")))
    assert motiv.startswith("Nișă îndepărtată: nicio temă de domeniu a brandului (gătit, recenzii de mâncare) nu apare")
    assert "(are în comun doar: lifestyle)" in motiv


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
    dublate = replace(TROTINETE, categorii=("Travel", "travel", "Cooking"))  # domeniu de rezervă: Travel, travel
    motiv = motiv_calitate(evalueaza_talent(dublate, talent("profa-de-social-media")))
    assert motiv.startswith("Nișă îndepărtată: nicio temă de domeniu a brandului (călătorii) nu apare")
    assert motiv.count("călătorii") == 1 and "_" not in motiv
