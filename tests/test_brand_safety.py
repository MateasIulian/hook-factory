from app.models.piesa import Cuvant, Vers
from app.services.brand_safety import (
    Element,
    RaportBrandSafety,
    candidati_lexicon,
    in_interval,
    nivel_general,
)


def test_lexiconul_gaseste_cuvintele_cu_timpii_lor() -> None:
    cuvinte = [Cuvant(text="Did", de_la=46.7, pana_la=46.9, probabilitate=0.9),
               Cuvant(text="bitch?", de_la=48.9, pana_la=49.3, probabilitate=0.8),
               Cuvant(text="paharele", de_la=128.1, pana_la=128.8, probabilitate=0.7),
               Cuvant(text="Dansăm", de_la=130.0, pana_la=130.5, probabilitate=0.9)]
    gasite = candidati_lexicon([], cuvinte)
    assert [(e.text, e.categorie, e.nivel, e.de_la) for e in gasite] == [
        ("bitch?", "limbaj_vulgar", "nepotrivit", 48.9), ("paharele", "alcool", "atentie", 128.1)]
    assert nivel_general(gasite) == "nepotrivit"


def test_fara_timpi_pe_cuvinte_ia_timpii_versului_si_ignora_diacriticele() -> None:
    gasite = candidati_lexicon([Vers(de_la=12.0, pana_la=15.0, text="Ăsta nu-i un jaf cu crimă")], [])
    assert {(e.text, e.categorie) for e in gasite} == {("jaf", "violenta"), ("crimă", "violenta")}
    assert all((e.de_la, e.pana_la) == (12.0, 15.0) for e in gasite)


def test_avertismentele_din_fragment_ignora_ce_e_ok() -> None:
    e = lambda t, nivel: Element(de_la=t, pana_la=t + 0.5, categorie="alcool", text="x", nivel=nivel, motiv="m")  # noqa: E731
    raport = RaportBrandSafety(nivel_general="atentie", rezumat="r", elemente=[e(10, "ok"), e(12, "atentie"), e(40, "nepotrivit")])
    assert [x.de_la for x in in_interval(raport, 5, 20)] == [12]
