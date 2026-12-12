import time
from pathlib import Path

import pytest

from app.config import setari
from app.models.control import RaportControl, VerdictPlan
from app.models.idei import Cadru, Fragment, Idee, IdeeSalvata, Plan
from app.models.job import Job
from app.services import film, joburi
from app.services.claude import Optiuni, comanda
from app.services.control_calitate import cerere_control, momente_control


def test_trei_momente_in_fereastra_folosita() -> None:
    assert momente_control(1.0, 6.0) == [1.15, 3.5, 5.85]


def test_claude_poate_citi_cadrele() -> None:
    optiuni = Optiuni(model="m", effort="high", tools="Read", permise=["Read"], directoare=["/tmp/cadre"])
    cmd = comanda("claude", "sistem", RaportControl, optiuni)
    assert cmd[cmd.index("--tools") + 1] == "Read" and cmd[cmd.index("--add-dir") + 1] == "/tmp/cadre"


def test_cererea_are_planurile_promptul_si_cadrele() -> None:
    salvata = IdeeSalvata(
        idee=Idee(idee_id="i_x", titlu="Jaf", rezumat="r", personaj="ea și el",
                  planuri=[Plan(descriere="el NU mai poartă ochelari", miscare="ea râde")],
                  cadre=[Cadru(de_la=0, pana_la=4.5, plan=1)], text_ecran=[]),
        piesa_id="p_x", durata=20, format="mini_film", fragment=Fragment(start=0, final=20, motiv="m"),
    )
    text = cerere_control(salvata, ["she laughs"], {1: [("1 (video, 0.2 s)", Path("/c/plan_01_1.jpg"))]})

    assert "PLANUL 1 (în clip la 0.0–4.5 s)" in text and "el NU mai poartă ochelari" in text
    assert "Promptul video folosit: she laughs" in text and "/c/plan_01_1.jpg" in text


def test_un_plan_se_regenereaza_o_singura_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(setari(), "dir_output", tmp_path)
    verdict = VerdictPlan(plan=2, defecte=[], in_imaginea_de_start=False, regenerare=True, prompt_corectat="p")
    joburi.salveaza(Job(job="j_x", idee_id="i_x", tip="film", stare="gata", progres=100, etapa="gata",
                        credite_estimate=0, pornit_la=time.time(),
                        control_calitate=RaportControl(planuri=[verdict]), planuri_regenerate=[2]))

    with pytest.raises(film.EroareGenerare, match="deja regenerate"):
        film.regenereaza_dupa_control("j_x", [2])
