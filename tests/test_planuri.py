from pathlib import Path

import pytest

from app.models.idei import Cadru, Fragment, Idee, IdeeClaude, IdeeSalvata, Plan
from app.services.claude import EroareClaude
from app.services.clip import cadre_din_idee, momente_in_plan
from app.services.idei import max_planuri, normalizeaza_planuri


def idee(planuri: int, cadre: list[tuple[float, float, int]]) -> IdeeClaude:
    return IdeeClaude(
        titlu="t",
        rezumat="r",
        personaj="p",
        planuri=[Plan(descriere=f"p{i}", miscare="m") for i in range(1, planuri + 1)],
        cadre=[Cadru(de_la=a, pana_la=b, plan=p) for a, b, p in cadre],
        text_ecran=[],
    )


@pytest.mark.parametrize(("durata", "limita"), [(20, 6), (40, 12), (60, 18)])
def test_max_planuri(durata: int, limita: int) -> None:
    assert max_planuri(durata) == limita


def test_planuri_peste_limita_si_nefolosite() -> None:
    # 8 planuri, limită 6; planul 2 nefolosit; tăieturi spre planurile 7 și 8 (peste limită)
    brut = idee(8, [(0, 2, 3), (2, 4, 7), (4, 6, 1), (6, 8, 3), (8, 10, 8)])

    curat = normalizeaza_planuri(brut, 6)

    assert [p.descriere for p in curat.planuri] == ["p3", "p1", "p2"]  # 7→1, 8→2 (modulo 6)
    assert [c.plan for c in curat.cadre] == [1, 2, 2, 1, 3]
    assert all(1 <= c.plan <= len(curat.planuri) for c in curat.cadre)


def test_fara_planuri() -> None:
    with pytest.raises(EroareClaude):
        normalizeaza_planuri(idee(0, [(0, 20, 1)]), 6)


def test_momente_diferite_in_acelasi_plan() -> None:
    cadre = [Cadru(de_la=0, pana_la=2, plan=1), Cadru(de_la=2, pana_la=4, plan=2), Cadru(de_la=4, pana_la=6, plan=1),
             Cadru(de_la=6, pana_la=8, plan=1), Cadru(de_la=8, pana_la=13, plan=3)]

    momente = momente_in_plan(cadre)

    assert momente[0] == 0.0 and momente[2] == 2.0 and momente[3] == 4.0  # planul 1: ferestre consecutive
    assert momente[1] == 0.0 and momente[4] == 0.0  # planuri folosite o singură dată


def test_momentele_cu_miscare_fara_suprapunere() -> None:
    # 6 s de video la pas 0,1 s: liniște, mișcare între 2 și 3 s, liniște, mișcare între 4,5 și 5,5 s
    miscari = [0.0] * 60
    miscari[20:30] = [1.0] * 10
    miscari[45:55] = [1.0] * 10
    cadre = [Cadru(de_la=0, pana_la=1, plan=1), Cadru(de_la=1, pana_la=2, plan=2), Cadru(de_la=2, pana_la=3, plan=1)]

    momente = momente_in_plan(cadre, {1: miscari})

    assert momente[0] == pytest.approx(2.0) and momente[2] == pytest.approx(4.5)  # ambele pe mișcare, în ordine
    assert momente[1] == 0.0  # planul 2 nu are video analizat


def test_momentele_care_nu_incap_se_intind_pe_video() -> None:
    cadre = [Cadru(de_la=0, pana_la=4, plan=1), Cadru(de_la=4, pana_la=8, plan=1)]

    assert momente_in_plan(cadre, {1: [0.1] * 50}) == [0.0, 1.0]  # 8 s în 5 s de video


def test_taieturile_iau_imaginea_planului() -> None:
    salvata = IdeeSalvata(
        idee=Idee(idee_id="i_x", **idee(2, [(0, 2, 1), (2, 4, 2), (4, 20, 1)]).model_dump()),
        piesa_id="p_x",
        durata=20,
        format="pov",
        fragment=Fragment(start=0, final=20, motiv="m"),
    )
    imagini = [Path("plan_01.jpg"), Path("plan_02.jpg")]

    cadre = cadre_din_idee(salvata, imagini)

    assert [c.imagine.name for c in cadre] == ["plan_01.jpg", "plan_02.jpg", "plan_01.jpg"]
    assert cadre[0].inceput_sursa == 0.0 and cadre[2].pana_la == 20


def test_planul_momentului_cheie() -> None:
    from app.services.prompturi_imagini import plan_moment_cheie

    def salvata(moment: float) -> IdeeSalvata:
        return IdeeSalvata(
            idee=Idee(idee_id="i_x", **idee(3, [(0, 9, 1), (9, 18, 2), (18, 30, 3)]).model_dump()),
            piesa_id="p_x", durata=30, format="mini_film",
            fragment=Fragment(start=0, final=30, motiv="m", moment_cheie=moment),
        )

    assert plan_moment_cheie(salvata(17.9)) == 3  # cu 0,1 s înaintea tăieturii planului 3
    assert plan_moment_cheie(salvata(12.0)) == 2
