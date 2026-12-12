import pytest

from app.models.talente import Reach, Recomandare, Talent
from app.services.talente.catalog import catalog
from app.services.talente.reach import cpm, estimeaza_reach, ordoneaza


def talent(talent_id: str) -> Talent:
    return next(t for t in catalog().talente if t.id == talent_id)


def test_killa_fonic_aproximativ_9_eur_pe_1000() -> None:
    reach = estimeaza_reach(talent("killa-fonic"), 3, ["tiktok", "instagram"])  # mid, 214.000 mediane
    assert reach.vizualizari_mediane == 214_000
    assert reach.vizualizari_estimate == 642_000
    assert reach.cost_estimat_eur == 5_700  # mijlocul plajei mid (1.900) × 3 livrabile
    assert reach.cpm_estimat_eur == 9
    assert (reach.platforma, reach.estimat, reach.nota) == ("tiktok", True, None)


def test_the_motans_aproximativ_550_eur_pe_1000() -> None:
    reach = estimeaza_reach(talent("the-motans"), 3, ["tiktok"])  # macro, 10.000 mediane
    assert reach.cost_estimat_eur == 16_500
    assert reach.cpm_estimat_eur == 550


@pytest.mark.parametrize("nr_livrabile", [1, 3, 10])
def test_cpm_nu_depinde_de_numarul_de_livrabile(nr_livrabile: int) -> None:
    assert estimeaza_reach(talent("killa-fonic"), nr_livrabile, ["tiktok"]).cpm_estimat_eur == 9


@pytest.mark.parametrize("talent_id", ["corina-hendler", "carmen-fit"])  # mediane null; Carmen Fit nu are TikTok
def test_fara_date_cifrele_sunt_null_nu_zero(talent_id: str) -> None:
    reach = estimeaza_reach(talent(talent_id), 3, ["tiktok"])
    assert reach.vizualizari_mediane is None
    assert reach.vizualizari_estimate is None
    assert reach.cost_estimat_eur is None
    assert reach.cpm_estimat_eur is None
    assert reach.nr_livrabile == 3
    assert reach.nota == "date insuficiente"


def test_la_mega_cpm_null_iar_vizualizarile_se_afiseaza() -> None:
    reach = estimeaza_reach(talent("inna"), 3, ["tiktok"])
    assert reach.vizualizari_estimate == 360_000
    assert reach.cost_estimat_eur is None
    assert reach.cpm_estimat_eur is None
    assert reach.nota == "Premium, la cerere"


@pytest.mark.parametrize("platforme", [["instagram", "facebook"], None])
def test_nota_cand_tiktok_nu_e_dorit(platforme: list | None) -> None:
    assert estimeaza_reach(talent("killa-fonic"), 3, platforme).nota == "estimare pe TikTok"
    assert estimeaza_reach(talent("olivia-addams"), 3, platforme).nota == (
        "date insuficiente; Premium, la cerere; estimare pe TikTok"
    )


def test_cpm_fara_cost_sau_vizualizari_e_null() -> None:
    assert cpm(None, 1000) is None
    assert cpm(1000, None) is None
    assert cpm(1000, 0) is None


def recomandare(talent_id: str, scor: int, cpm_eur: int | None) -> Recomandare:
    reach = Reach(vizualizari_mediane=None, nr_livrabile=3, vizualizari_estimate=None, cost_estimat_eur=None,
                  cpm_estimat_eur=cpm_eur, nota=None)
    return Recomandare.model_construct(talent_id=talent_id, scor=scor, reach=reach)


def test_ordonarea_dupa_rentabilitate() -> None:
    dupa_scor = [recomandare("a", 80, None), recomandare("b", 70, 550), recomandare("c", 60, 9),
                 recomandare("d", 50, None), recomandare("e", 40, 9)]

    assert [r.talent_id for r in ordoneaza(dupa_scor, "rentabilitate")] == ["c", "e", "b", "a", "d"]
    assert ordoneaza(dupa_scor, "potrivire") == dupa_scor


@pytest.mark.parametrize(
    ("platforme", "principala"),
    [(["facebook", "instagram"], False), (["tiktok"], True), (["instagram", "tiktok"], True), (None, True), ([], True)],
)
def test_afisare_principala_doar_cand_tiktok_e_dorit_sau_nu_s_au_ales_platforme(
    platforme: list | None, principala: bool
) -> None:
    reach = estimeaza_reach(talent("killa-fonic"), 3, platforme)
    assert reach.afisare_principala is principala
    assert reach.cpm_estimat_eur == 9  # cifrele rămân aceleași; se schimbă doar cum le arată interfața
