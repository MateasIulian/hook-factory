from dataclasses import replace
from typing import Any

import pytest

from app.models.talente import BrandVizibil, Talent
from app.services.talente import config as c
from app.services.talente.catalog import catalog
from app.services.talente.scorare import (
    Criterii,
    alege_top,
    evalueaza,
    evalueaza_talent,
    interval_varsta,
    modificator_atentie,
    plaja_pret,
    scor_buget,
    scor_nisa,
    scor_platforme,
    scor_public,
    scor_valori,
    suprapunere_intervale,
    teme,
    teme_domeniu,
)

BAZA = Criterii(
    valori=("autenticitate", "creativitate"),
    ton=("energic",),
    interese=("hip-hop",),
    categorii=("videoclipuri_muzicale",),
    categorie_produs="altele",
    teme_evitate=(),
    buget=3000,
    varsta=(18, 30),
    platforme=("tiktok", "instagram"),
)

CONT_ZERO = Criterii(
    valori=("educatie", "accesibilitate", "inovatie_tech"),
    ton=("educativ", "amuzant"),
    interese=("social media", "cariera", "trenduri TikTok"),
    categorii=("tutoriale_educative", "clipuri_scurte", "TikTok"),
    categorie_produs="fintech_banking",
    teme_evitate=(),
    buget=1500,
    varsta=(18, 26),
    platforme=("tiktok", "instagram"),
)


def talent(talent_id: str, **modificari: Any) -> Talent:
    original = next(t for t in catalog().talente if t.id == talent_id)
    return original.model_copy(update=modificari) if modificari else original


def cu_public(talent_id: str, varsta: str | None, interese: list[str] | None = None) -> Talent:
    t = talent(talent_id)
    public = t.public_estimat.model_copy(update={"varsta": varsta, "interese": interese or t.public_estimat.interese})
    return t.model_copy(update={"public_estimat": public})


# --- Componentele, pe cazuri limită ---


def test_valori() -> None:
    killa = talent("killa-fonic")  # autenticitate, creativitate; ton energic
    assert scor_valori((), ("energic",), killa) is None
    assert scor_valori(("autenticitate", "creativitate"), ("energic",), killa) == pytest.approx(1.0)
    assert scor_valori(("familie", "sport_miscare"), ("premium",), killa) == 0.0
    # a doua valoare din trei: 0,7 / (1 + 0,7 + 0,5)
    assert scor_valori(("familie", "creativitate", "umor"), ("premium",), killa) == pytest.approx(0.8 * 0.7 / 2.2)


def test_valori_fara_ton_la_brand_e_neutru_pe_partea_de_ton() -> None:
    assert scor_valori(("familie",), (), talent("killa-fonic")) == pytest.approx(0.2 * c.VALOARE_NEUTRA)


def test_public() -> None:
    killa = talent("killa-fonic")  # 18-24: hip-hop, streetwear, cultura urbana
    assert scor_public(None, ("hip-hop",), killa) is None
    assert scor_public((18, 24), ("hip-hop", "streetwear", "cultura urbana"), killa) == pytest.approx(1.0)
    assert scor_public((40, 60), ("gastronomie",), killa) == 0.0
    assert scor_public((18, 24), (), killa) == pytest.approx(0.6 + 0.4 * c.VALOARE_NEUTRA)


def test_suprapunerea_intervalelor() -> None:
    assert suprapunere_intervale((18, 24), (18, 24)) == 1.0
    assert suprapunere_intervale((18, 25), (26, 40)) == 0.0
    assert suprapunere_intervale((18, 25), (18, 34)) == pytest.approx(8 / 17)
    assert interval_varsta("18-24") == (18, 24)
    assert interval_varsta(None) is None and interval_varsta("tineri") is None


def test_nisa() -> None:
    noua = talent("noua-unspe")
    assert scor_nisa((), noua) is None
    assert scor_nisa(("Beauty & Fashion", "Artists"), noua) == 0.5
    assert scor_nisa(("retete",), noua) == 0.0
    assert scor_nisa(("beauty", "Artists"), noua) == 1.0


def test_buget_sub_minim_scade_liniar() -> None:
    assert scor_buget(None, "micro") is None
    assert scor_buget(800, "mid") == 1.0
    assert scor_buget(20_000, "micro") == 1.0
    assert scor_buget(400, "mid") == 0.0  # jumătate din minim
    assert scor_buget(600, "mid") == pytest.approx(0.5)
    assert scor_buget(0, "micro") == 0.0


@pytest.mark.parametrize(("buget", "asteptat"), [(1500, 0.1), (7999, 0.1), (8000, 0.5), (50_000, 0.5)])
def test_buget_la_mega(buget: float, asteptat: float) -> None:
    assert scor_buget(buget, "mega") == asteptat
    assert plaja_pret("mega").premium_la_cerere is True


def test_pragul_mega_e_maximul_de_la_macro() -> None:
    assert c.PLAJE_PRET["macro"][1] == c.PRAG_BUGET_MEGA


def test_platforme() -> None:
    corina = talent("corina-hendler")  # doar instagram și tiktok
    assert scor_platforme(None, corina) is None
    assert scor_platforme((), corina) is None
    assert scor_platforme(("youtube", "facebook"), corina) == 0.0  # lipsă = zero
    assert scor_platforme(("tiktok", "instagram"), corina) == 1.0
    assert scor_platforme(("facebook", "instagram"), talent("killa-fonic")) == 0.5  # facebook 5.000 < 10.000


@pytest.mark.parametrize(("rata", "puncte"), [(None, 0), (2.7, 5), (1.0, 5), (0.1, 0), (0.03, -3), (0.02, -3)])
def test_modificator_de_atentie(rata: float | None, puncte: float) -> None:
    assert modificator_atentie(rata) == puncte


def test_ponderile_insumeaza_1() -> None:
    assert sum(c.PONDERI.values()) == pytest.approx(1.0)
    assert pytest.approx(1.0) == c.POND_VALORI_SUPRAPUNERE + c.POND_VALORI_TON
    assert pytest.approx(1.0) == c.POND_PUBLIC_VARSTA + c.POND_PUBLIC_INTERESE


# --- null e neutru, nu zero ---


def test_null_nu_da_niciodata_zero() -> None:
    fara_date = cu_public("carmen-fit", None)  # tiktok_rata_vizualizare: null (fără TikTok), vârstă necunoscută
    brand = replace(BAZA, platforme=None, buget=None, valori=(), categorii=())
    evaluare = evalueaza_talent(brand, fara_date)

    assert evaluare.modificator == 0
    detaliat = evaluare.scor_detaliat.model_dump()
    assert set(evaluare.componente_neutre) == {"valori", "public", "nisa", "buget", "platforme"}
    for componenta in evaluare.componente_neutre:
        assert detaliat[componenta] == c.VALOARE_NEUTRA != 0
    assert evaluare.scor == pytest.approx(c.VALOARE_NEUTRA * 100)


def test_brand_fara_platforme_dorite() -> None:
    evaluare = evalueaza_talent(replace(BAZA, platforme=None), talent("killa-fonic"))
    assert evaluare.scor_detaliat.platforme == 0.5
    assert evaluare.componente_neutre == ["platforme"]


# --- Conflict de categorie și riscuri ---


def test_conflict_de_categorie_nu_schimba_scorul() -> None:
    noua = talent("noua-unspe")  # NYX Professional Makeup, cosmetice
    cu_conflict = evalueaza_talent(replace(BAZA, categorie_produs="cosmetice"), noua)
    fara_conflict = evalueaza_talent(replace(BAZA, categorie_produs="telecom"), noua)

    conflicte = [r for r in cu_conflict.riscuri if r.tip == "conflict_categorie"]
    assert [(r.brand_existent, r.categorie) for r in conflicte] == [("NYX Professional Makeup", "cosmetice")]
    assert conflicte[0].mesaj == "Posibil conflict de categorie, de verificat cu agenția."
    assert not [r for r in fara_conflict.riscuri if r.tip == "conflict_categorie"]
    assert cu_conflict.scor == fara_conflict.scor


def test_altele_nu_produce_conflict() -> None:
    t = talent("chef-malai", branduri_vizibile=[BrandVizibil(nume="X", categorie="altele")])
    assert not [r for r in evalueaza_talent(BAZA, t).riscuri if r.tip == "conflict_categorie"]


def test_riscuri_din_atentie_si_date_vechi() -> None:
    riscuri = evalueaza_talent(BAZA, talent("inna")).riscuri
    assert ("atentie_brand", "Nivel mega: colaborare doar la cerere, prin agenție.") in [(r.tip, r.mesaj) for r in riscuri]
    vechi = evalueaza_talent(BAZA, talent("iulian-leca")).riscuri  # platforma principală: instagram, sursa GTU
    assert any(r.tip == "date_vechi" and "instagram" in r.mesaj for r in vechi)
    assert not [r for r in evalueaza_talent(BAZA, talent("irina-rimes")).riscuri if r.tip == "date_vechi"]


# --- Filtre dure ---


def test_categorie_restrictionata_exclude_publicul_cu_minori() -> None:
    alcool = replace(BAZA, categorie_produs="alcool")
    evaluari, excluse = evalueaza(alcool, [talent("iuliana-beregoi"), talent("selly"), talent("killa-fonic")])
    assert {e.talent_id for e in excluse} == {"iuliana-beregoi", "selly"}
    assert [e.talent.id for e in evaluari] == ["killa-fonic"]
    assert "restricționată" in excluse[0].motiv


def test_categorie_restrictionata_cu_varsta_necunoscuta_nu_exclude() -> None:
    necunoscut = cu_public("killa-fonic", None)
    evaluari, excluse = evalueaza(replace(BAZA, categorie_produs="pariuri"), [necunoscut])
    assert not excluse
    assert ("public_necunoscut", "Public necunoscut pentru categorie restricționată.") in [
        (r.tip, r.mesaj) for r in evaluari[0].riscuri
    ]


def test_varsta_sub_18_exclude_si_fara_mentiune() -> None:
    tanar = cu_public("killa-fonic", "16-24")
    _, excluse = evalueaza(replace(BAZA, categorie_produs="tutun"), [tanar])
    assert [e.talent_id for e in excluse] == ["killa-fonic"]


def test_teme_evitate_in_continut_sau_atentionari() -> None:
    teme = replace(BAZA, teme_evitate=("Versuri urbane", "beauty"))
    _, excluse = evalueaza(teme, [talent("killa-fonic"), talent("noua-unspe"), talent("the-motans")])
    assert {e.talent_id for e in excluse} == {"killa-fonic", "noua-unspe"}


# --- Determinism, ordine, buget ---


def test_scorul_e_determinist() -> None:
    assert evalueaza(CONT_ZERO, catalog().talente) == evalueaza(CONT_ZERO, catalog().talente)


def test_ordonare_dupa_scor() -> None:
    evaluari, _ = evalueaza(BAZA, catalog().talente)
    scoruri = [e.scor for e in evaluari]
    assert scoruri == sorted(scoruri, reverse=True)
    assert all(0 <= s <= 100 for s in scoruri)


def test_top_contine_un_talent_in_buget_cont_zero() -> None:
    evaluari, _ = evalueaza(CONT_ZERO, catalog().talente)
    top = alege_top(evaluari, 3, CONT_ZERO.buget)
    assert len(top) == 3
    assert any(e.in_buget for e in top)
    assert all(e.in_buget == (e.talent.nivel in ("micro", "mid")) for e in top)  # 1.500 € acoperă micro și mid


def test_top_inlocuieste_ultimul_cand_niciunul_nu_e_in_buget() -> None:
    evaluari = [evalueaza_talent(CONT_ZERO, talent(i)) for i in ("inna", "selly", "irina-rimes", "profa-de-social-media")]
    top = alege_top(evaluari, 3, 1500)
    assert [e.talent.id for e in top] == ["inna", "selly", "profa-de-social-media"]
    assert alege_top(evaluari, 3, None) == evaluari[:3]  # fără buget, regula nu se aplică


def test_plaje_de_pret() -> None:
    assert plaja_pret("mid").afisare == "800–3.000 EUR"
    assert plaja_pret("mega").afisare == "Premium, la cerere"
    assert plaja_pret("mega").min is None
    assert all(plaja_pret(n).eticheta == "Estimare orientativă de piață pe nivel, nu tarif GTU." for n in c.PLAJE_PRET)


# --- Atenționările contează doar prin subiect; băuturile energizante sunt restricționate ---


def test_atentionarile_conteaza_doar_prin_subiect() -> None:
    """„…evitați categoriile restricționate (alcool, pariuri)” și „…brandurile pentru copii” sunt sfaturi, nu conținut."""
    teme = replace(BAZA, teme_evitate=("alcool", "pariuri", "copii"))
    _, excluse = evalueaza(teme, [talent("iuliana-beregoi"), talent("selly"), talent("killa-fonic")])
    assert excluse == []


def test_subiectul_atentionarii_inca_exclude() -> None:
    _, excluse = evalueaza(replace(BAZA, teme_evitate=("minori",)), [talent("iuliana-beregoi"), talent("selly")])
    assert {e.talent_id for e in excluse} == {"iuliana-beregoi", "selly"}


def test_bauturile_energizante_sunt_restrictionate() -> None:
    energizanta = replace(BAZA, categorie_produs="bauturi_energizante")
    evaluari, excluse = evalueaza(energizanta, [talent("iuliana-beregoi"), talent("selly"), talent("killa-fonic")])
    assert {e.talent_id for e in excluse} == {"iuliana-beregoi", "selly"}
    assert {e.motiv for e in excluse} == {"Public estimat cu minori; vânzarea către minori e interzisă (Legea 42/2024)"}
    assert [e.talent.id for e in evaluari] == ["killa-fonic"]  # public 18-24, fără mențiune despre minori


# --- Pragul de nișă pe teme de domeniu (v5.9) ---

TROTINETE = Criterii(
    valori=("educatie", "accesibilitate"),
    ton=("relaxat",),
    interese=(),
    categorii=("TikTok", "Content Creators", "Vloggers", "lifestyle_zilnic", "travel", "clipuri_scurte"),
    categorie_produs="altele",
    teme_evitate=(),
    buget=1500,
    varsta=(18, 35),
    platforme=("tiktok", "instagram"),
)
CAFENEA = replace(
    TROTINETE, categorii=("Cooking", "food_review", "lifestyle", "lifestyle_zilnic"), teme_domeniu=("Cooking", "food_review")
)


def test_temele_brandului_sunt_categoriile_fara_generice() -> None:
    assert teme(TROTINETE.categorii) == ("lifestyle_zilnic", "travel")
    assert teme(("tiktok", "Travel", "content creators")) == ("Travel",)  # fără majuscule și diacritice


def test_temele_de_domeniu_alese_in_profil() -> None:
    assert teme_domeniu(CAFENEA) == ("Cooking", "food_review")
    assert teme_domeniu(replace(CAFENEA, teme_domeniu=("TikTok", "food_review"))) == ("food_review",)  # fără generice


def test_fara_teme_de_domeniu_se_folosesc_primele_doua_teme() -> None:
    assert teme_domeniu(TROTINETE) == ("lifestyle_zilnic", "travel")  # profil vechi sau de rezervă
    assert teme_domeniu(replace(CAFENEA, teme_domeniu=("TikTok",))) == ("Cooking", "food_review")  # doar generice


def test_fara_tema_de_domeniu_comuna_scorul_final_e_plafonat() -> None:
    evaluare = evalueaza_talent(TROTINETE, talent("profa-de-social-media"))

    assert evaluare.domeniu_comune == [] and evaluare.sub_prag_nisa
    assert evaluare.scor_brut > c.PLAFON_NISA and evaluare.scor == c.PLAFON_NISA
    assert evaluare.componente["nisa"] == pytest.approx(2 / 6)  # componenta `nisa` nu se schimbă


def test_cu_o_tema_de_domeniu_comuna_scorul_ramane() -> None:
    evaluare = evalueaza_talent(CAFENEA, talent("domnisoara-ovaz"))
    assert evaluare.domeniu_comune and not evaluare.sub_prag_nisa
    assert evaluare.scor == evaluare.scor_brut


def test_o_tema_secundara_comuna_nu_scapa_de_plafon() -> None:
    evaluare = evalueaza_talent(CAFENEA, talent("iulian-leca"))  # are doar „Lifestyle”, nu gătit sau food review
    assert evaluare.teme_comune and evaluare.domeniu_comune == [] and evaluare.sub_prag_nisa
    assert evaluare.scor <= c.PLAFON_NISA


def test_talentul_fara_nisa_nu_trece_doar_pe_buget_si_valori() -> None:
    profa, corina = talent("profa-de-social-media"), talent("corina-hendler")
    assert evalueaza_talent(TROTINETE, profa).scor_brut > evalueaza_talent(TROTINETE, corina).scor_brut
    evaluari, _ = evalueaza(TROTINETE, [profa, corina])
    assert [e.talent.id for e in evaluari] == ["corina-hendler", "profa-de-social-media"]


def test_fara_teme_pragul_nu_se_aplica() -> None:
    doar_generice = replace(TROTINETE, categorii=("TikTok", "clipuri_scurte"))
    evaluare = evalueaza_talent(doar_generice, talent("profa-de-social-media"))
    assert evaluare.teme_domeniu == () and not evaluare.sub_prag_nisa
    assert evaluare.scor == evaluare.scor_brut


def test_intre_plafonate_decide_scorul_dinainte_de_plafon() -> None:
    fara_potrivire = replace(TROTINETE, categorii=("Parenting & Family",), buget=50_000)
    evaluari, _ = evalueaza(fara_potrivire, catalog().talente)
    plafonate = [e for e in evaluari if e.sub_prag_nisa and e.scor == c.PLAFON_NISA]
    assert len(plafonate) >= 2
    chei = [(e.scor, e.scor_brut) for e in evaluari]
    assert chei == sorted(chei, reverse=True)
