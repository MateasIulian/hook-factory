"""Denumirile pentru oameni ale codurilor din catalog (temele din motiv_calitate, motivele de rezervă)."""

import pytest

from app.services.talente import vocabular
from app.services.talente.text import eticheta, etichete


@pytest.mark.parametrize(
    ("cod", "text"),
    [
        ("retete", "rețete"),
        ("lifestyle_zilnic", "viața de zi cu zi"),
        ("Travel", "călătorii"),
        ("travel", "călătorii"),
        ("Beauty & Fashion", "beauty și modă"),
        ("fashion_beauty", "beauty și modă"),
        ("Lifestyle", "lifestyle"),
        ("TikTok", "TikTok"),
        ("Cod_Necunoscut", "cod necunoscut"),  # fără `_`, litere mici
    ],
)
def test_eticheta(cod: str, text: str) -> None:
    assert eticheta(cod) == text


def test_fara_dubluri_dupa_normalizare_in_ordine() -> None:
    assert etichete(["Travel", "travel", "Lifestyle", "lifestyle_zilnic", "Beauty & Fashion", "fashion_beauty"]) == [
        "călătorii", "lifestyle", "viața de zi cu zi", "beauty și modă",
    ]


def test_niciun_cod_din_vocabular_nu_apare_cu_underscore() -> None:
    for cod in [*vocabular.categorii_nisa(), *vocabular.valori()]:
        assert "_" not in eticheta(cod), cod
