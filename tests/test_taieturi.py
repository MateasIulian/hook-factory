import pytest

from app.models.idei import Cadru, IdeeClaude, Plan, TextEcran
from app.services.taieturi import (
    MAX_TAIETURA,
    aplica_reguli,
    cu_titlu,
    imparte_lungi,
    plan_la_moment,
)

BEATURI = [round(0.5 * i, 3) for i in range(1, 60)]  # 120 BPM, un beat la 0,5 s


def idee(cadre: list[tuple[float, float, int]], texte: list[tuple[float, float, str]] = ()) -> IdeeClaude:
    return IdeeClaude(
        titlu="t",
        rezumat="r",
        personaj="p",
        planuri=[Plan(descriere=f"p{i}", miscare="m") for i in range(1, max(c[2] for c in cadre) + 1)],
        cadre=[Cadru(de_la=a, pana_la=b, plan=p) for a, b, p in cadre],
        text_ecran=[TextEcran(de_la=a, pana_la=b, text=t) for a, b, t in texte],
    )


# „Jaf de vară”: 30 s, 6 planuri, planurile 2–5 repetate, momentul-cheie la 9,25 s pe planul 3
JAF = idee(
    [(0, 3, 1), (3, 6.78, 2), (6.78, 11.17, 3), (11.17, 14.49, 4), (14.49, 17, 5), (17, 20, 4),
     (20, 22.5, 3), (22.5, 25, 5), (25, 27.66, 2), (27.66, 30, 6)],
    [(0, 2.8, "Într-o vară…"), (3.48, 6.38, "…un jaf"), (12.49, 16.29, "Ținta: o inimă."), (27.66, 29.86, "Bambolina")],
)


def test_formatele_cinematice_folosesc_fiecare_plan_o_singura_data() -> None:
    rezultat = aplica_reguli(JAF, "teaser_film", BEATURI, 30, 9.25, "Bambolina")
    cadre = rezultat.cadre

    assert [c.plan for c in cadre] == [1, 2, 3, 4, 5, 6]  # o tăietură pe plan, în ordinea poveștii
    assert cadre[0].de_la == 0 and all(a.pana_la == b.de_la for a, b in zip(cadre, cadre[1:]))  # consecutive
    assert all(c.pana_la - c.de_la <= MAX_TAIETURA + 1e-9 for c in cadre)  # regula 3
    assert all(c.pana_la in BEATURI for c in cadre[:-1])  # tăieturile pe beat
    assert cadre[2].de_la == 9.0 or cadre[2].de_la == 9.5  # planul-cheie pornește pe beat-ul momentului
    assert cadre[-1].pana_la < 30  # 4 planuri × 5 s nu ajung până la 30 s: finalul rămâne negru


def test_textele_raman_pe_planul_lor_si_titlul_la_final() -> None:
    rezultat = aplica_reguli(JAF, "teaser_film", BEATURI, 30, 9.25, "Bambolina")
    pe_plan = {c.plan: c for c in rezultat.cadre}
    texte = {t.text: t for t in rezultat.text_ecran}

    for text, plan in [("Într-o vară…", 1), ("…un jaf", 2), ("Ținta: o inimă.", 4)]:
        assert pe_plan[plan].de_la <= texte[text].de_la and texte[text].pana_la <= pe_plan[plan].pana_la
    titlu = rezultat.text_ecran[-1]
    assert titlu.text == "Bambolina" and titlu.pana_la == 30
    assert titlu.de_la <= rezultat.cadre[-1].pana_la - 1.0  # apare peste imagine, rămâne pe negru
    assert [t.text for t in rezultat.text_ecran].count("Bambolina") == 1


def test_regulile_sunt_idempotente() -> None:
    o_data = aplica_reguli(JAF, "teaser_film", BEATURI, 30, 9.25, "Bambolina")
    de_doua_ori = aplica_reguli(o_data, "teaser_film", BEATURI, 30, 9.25, "Bambolina")

    assert de_doua_ori.cadre == o_data.cadre and de_doua_ori.text_ecran == o_data.text_ecran


def test_maximul_video_al_planului_limiteaza_taietura() -> None:
    rezultat = aplica_reguli(JAF, "teaser_film", BEATURI, 30, 9.25, "Bambolina", maxime_plan={1: 3.0})

    assert rezultat.cadre[0].pana_la <= 3.0


def test_formatele_rapide_pastreaza_repetitiile_dar_impart_taieturile_lungi() -> None:
    brut = idee([(0, 2, 1), (2, 9, 2), (9, 11, 1), (11, 20, 3)], [(0, 3, "POV: test")])

    rezultat = aplica_reguli(brut, "pov", BEATURI, 20, None, "Titlu")

    assert [c.plan for c in rezultat.cadre] == [1, 2, 2, 1, 3, 3]
    assert all(c.pana_la - c.de_la <= MAX_TAIETURA for c in rezultat.cadre)
    assert rezultat.text_ecran[0].text == "POV: test" and rezultat.text_ecran[0].pana_la == 3
    assert rezultat.text_ecran[-1].text == "Titlu"


def test_imparte_pe_beat_aproape_de_mijloc() -> None:
    assert [(c.de_la, c.pana_la) for c in imparte_lungi([Cadru(de_la=2, pana_la=9, plan=1)], BEATURI)] == [(2, 5.5), (5.5, 9)]


def test_titlul_opreste_textele_de_dinainte_si_inlocuieste_titlul_vechi() -> None:
    texte = [TextEcran(de_la=15, pana_la=19, text="ultimul"), TextEcran(de_la=19.5, pana_la=20, text="„Titlu”")]

    rezultat = cu_titlu(texte, "Titlu", 20, 20, BEATURI)

    assert [(t.text, t.de_la, t.pana_la) for t in rezultat] == [("ultimul", 15, 17.5), ("Titlu", 17.5, 20)]


@pytest.mark.parametrize(("moment", "plan"), [(17.9, 3), (12.0, 2), (None, None)])
def test_planul_de_la_moment(moment: float | None, plan: int | None) -> None:
    cadre = [Cadru(de_la=0, pana_la=9, plan=1), Cadru(de_la=9, pana_la=18, plan=2), Cadru(de_la=18, pana_la=30, plan=3)]
    assert plan_la_moment(cadre, moment) == plan


def test_clipul_erou_accepta_taieturi_de_12_beaturi() -> None:
    beaturi = [round(0.43 * i, 3) for i in range(1, 70)]  # ~140 BPM: 11 beat-uri = 4,73 s, 12 = 5,16 s
    brut = idee([(0, 5, 1), (5, 10, 2), (10, 15, 3), (15, 20, 4), (20, 25, 5), (25, 30, 6)])

    la_5 = aplica_reguli(brut, "mini_film", beaturi, 30, None, "")
    la_12_beaturi = aplica_reguli(brut, "mini_film", beaturi, 30, None, "", max_taietura=5.2)

    assert la_5.cadre[-1].pana_la < 29.0  # cu 5 s: final negru
    assert la_12_beaturi.cadre[-1].pana_la == 30  # cu 12 beat-uri: imaginea ține până la final
