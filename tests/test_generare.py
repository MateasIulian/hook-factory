import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import setari
from app.models.idei import Cadru, Fragment, Idee, IdeeSalvata, Plan
from app.services import generare, joburi, magnific, stocare
from app.services.prompturi_imagini import prompt_personaj, prompt_plan


def idee_salvata(piesa_id: str, planuri: int = 3, format: str = "mini_film", taieturi_pe_plan: int = 1) -> IdeeSalvata:
    """O idee cu `planuri` planuri; fiecare apare în `taieturi_pe_plan` tăieturi, alternând planurile."""
    n = planuri * taieturi_pe_plan
    pas = 20 / n
    idee = Idee(
        idee_id=stocare.genereaza_id("i"),
        titlu="t",
        rezumat="r",
        personaj="Ana, 22 de ani",
        planuri=[Plan(descriere=f"scena {i}", miscare="travelling lent") for i in range(planuri)],
        cadre=[Cadru(de_la=i * pas, pana_la=(i + 1) * pas, plan=i % planuri + 1) for i in range(n)],
        text_ecran=[],
    )
    salvata = IdeeSalvata(
        idee=idee, piesa_id=piesa_id, durata=20, format=format, fragment=Fragment(start=0, final=20, motiv="m")
    )
    stocare.salveaza_idee(salvata)
    return salvata


@pytest.fixture
def magnific_fals(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str | None]]:
    """Magnific simulat: fiecare „generare” scrie un fișier și întoarce un identificator."""
    generate: list[tuple[str, str | None]] = []

    def genereaza(prompt: str, destinatie: Path, referinta: str | None = None) -> tuple[str, Path]:
        cale = destinatie.with_suffix(".jpg")
        cale.write_bytes(b"img")
        generate.append((cale.name, referinta))
        return f"c_{len(generate)}", cale

    monkeypatch.setattr(magnific, "genereaza_imagine", genereaza)
    monkeypatch.setattr(magnific, "sold_credite", lambda: 10_000)
    monkeypatch.setattr(magnific, "cost_real", lambda ids: 65 * len(ids))
    monkeypatch.setattr(generare, "monteaza_idee", lambda salvata, imagini, iesire: iesire)
    monkeypatch.setattr(setari(), "dir_output", setari().dir_piese.parent / "output")
    return generate


@pytest.fixture
def piesa_id() -> str:
    return stocare.creeaza_piesa(b"mp3", "x")


def test_estimare() -> None:
    assert generare.estimeaza_credite(idee_salvata(stocare.creeaza_piesa(b"m", "x"), planuri=4)) == 5 * 65


def test_fluxul_complet(magnific_fals: list, piesa_id: str, tmp_path: Path) -> None:
    salvata = idee_salvata(piesa_id, planuri=3)
    pasi: list[tuple[int, str]] = []
    ids: list[str] = []

    clip, imagini = generare.genereaza_storyboard(salvata, tmp_path / "job", lambda p, e: pasi.append((p, e)), ids, {})

    assert clip == tmp_path / "job" / "clip.mp4"
    assert [i.name for i in imagini] == ["plan_01.jpg", "plan_02.jpg", "plan_03.jpg"]
    assert magnific_fals[0] == ("personaj.jpg", None)
    assert sorted(magnific_fals[1:]) == [(f"plan_0{i}.jpg", "c_1") for i in (1, 2, 3)]
    assert len(ids) == 4
    progres = [p for p, _ in pasi]
    assert progres == sorted(progres) and progres[-1] == 80
    assert pasi[-1][1] == "montaj"


def test_credite_insuficiente(magnific_fals: list, piesa_id: str, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(magnific, "sold_credite", lambda: 100)
    with pytest.raises(generare.EroareGenerare, match="insuficiente"):
        generare.genereaza_storyboard(idee_salvata(piesa_id), tmp_path, lambda p, e: None, [], {})
    assert magnific_fals == []


def test_prompturi_imagini(piesa_id: str) -> None:
    salvata = idee_salvata(piesa_id)
    assert "Ana, 22 de ani" in prompt_personaj(salvata)
    plan = prompt_plan(salvata, salvata.idee.planuri[0])
    assert "scena 0" in plan and "same person as in the reference" in plan and "No logos." in plan


def asteapta_job(client: TestClient, job: str) -> dict:
    for _ in range(100):
        stare = client.get(f"/clipuri/{job}").json()
        if stare["stare"] != "in_lucru":
            return stare
        time.sleep(0.05)
    raise AssertionError("jobul nu s-a terminat")


def test_rutele_genereaza_si_clipuri(client: TestClient, magnific_fals: list, piesa_id: str) -> None:
    salvata = idee_salvata(piesa_id, planuri=4)

    raspuns = client.post("/genereaza", json={"idee_id": salvata.idee.idee_id})
    assert raspuns.status_code == 200
    corp = raspuns.json()
    assert corp["credite_estimate"] == 325 and corp["job"].startswith("j_")

    stare = asteapta_job(client, corp["job"])
    assert set(stare) == {"job", "idee_id", "tip", "stare", "progres", "etapa", "video", "imagini", "cost_credite", "eroare"}
    assert stare["tip"] == "storyboard"
    assert stare["imagini"] == [f"/output/{corp['job']}/plan_0{i}.jpg" for i in (1, 2, 3, 4)]
    assert stare["stare"] == "gata" and stare["progres"] == 100
    assert stare["video"] == f"/output/{corp['job']}/clip.mp4"
    assert stare["cost_credite"] == 325
    job = joburi.citeste(corp["job"])
    assert job.durata_s is not None
    assert sorted(job.planuri_ids) == [1, 2, 3, 4] and set(job.planuri_ids.values()) <= set(job.identificatori)


def test_job_esuat_pastreaza_costul(client: TestClient, magnific_fals: list, piesa_id: str, monkeypatch) -> None:
    def montaj_esuat(*args):
        raise RuntimeError("FFmpeg a eșuat")

    monkeypatch.setattr(generare, "monteaza_idee", montaj_esuat)
    job = client.post("/genereaza", json={"idee_id": idee_salvata(piesa_id, planuri=2).idee.idee_id}).json()["job"]

    stare = asteapta_job(client, job)
    assert stare["stare"] == "eroare" and "FFmpeg" in stare["eroare"]
    assert stare["cost_credite"] == 3 * 65


def test_limita_pe_job(client: TestClient, magnific_fals: list, piesa_id: str, monkeypatch) -> None:
    monkeypatch.setattr(setari(), "limita_credite_job", 200)
    raspuns = client.post("/genereaza", json={"idee_id": idee_salvata(piesa_id, planuri=4).idee.idee_id})

    assert raspuns.status_code == 400 and "limita" in raspuns.json()["detail"]
    assert magnific_fals == []


def test_inexistente(client: TestClient) -> None:
    assert client.post("/genereaza", json={"idee_id": "i_lipsa"}).status_code == 404
    assert client.get("/clipuri/j_lipsa").status_code == 404


def test_personajul_se_refoloseste(magnific_fals: list, piesa_id: str, tmp_path: Path) -> None:
    salvata = idee_salvata(piesa_id, planuri=2)
    generare.genereaza_storyboard(salvata, tmp_path / "j1", lambda p, e: None, [], {})
    assert generare.estimeaza_credite(salvata) == 2 * 65  # personajul nu se mai plătește

    magnific_fals.clear()
    ids: list[str] = []
    generare.genereaza_storyboard(salvata, tmp_path / "j2", lambda p, e: None, ids, {})

    assert [nume for nume, _ in magnific_fals] != [] and "personaj.jpg" not in [n for n, _ in magnific_fals]
    assert {ref for _, ref in magnific_fals} == {"c_1"}  # cadrele folosesc personajul din prima rulare
    assert (tmp_path / "j2" / "personaj.jpg").read_bytes() == b"img"
    assert len(ids) == 2


@pytest.fixture
def video_fals(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Magnific video simulat: reține parametrii fiecărui video cerut."""
    from app.services import film

    cereri: list[dict] = []

    def genereaza_video(parametri: dict, destinatie: Path) -> tuple[str, Path]:
        cereri.append(parametri)
        cale = destinatie.with_suffix(".mp4")
        cale.write_bytes(b"mp4")
        return f"v_{len(cereri)}", cale

    monkeypatch.setattr(magnific, "genereaza_video", genereaza_video)
    monkeypatch.setattr(film, "prompturi_video", lambda salvata: [f"prompt {i}" for i in range(len(salvata.idee.planuri))])
    monkeypatch.setattr(film, "monteaza_idee", lambda salvata, surse, iesire: iesire)
    return cereri


def test_film_pe_storyboard_aprobat(client: TestClient, magnific_fals: list, video_fals: list, piesa_id: str) -> None:
    salvata = idee_salvata(piesa_id, planuri=3, taieturi_pe_plan=2)
    storyboard = asteapta_job(client, client.post("/genereaza", json={"idee_id": salvata.idee.idee_id}).json()["job"])
    ids_imagini = joburi.citeste(storyboard["job"]).planuri_ids

    raspuns = client.post(
        "/genereaza", json={"idee_id": salvata.idee.idee_id, "etapa": "film", "storyboard_job": storyboard["job"]}
    )
    from app.services import film as serviciu_film

    assert raspuns.status_code == 200
    assert raspuns.json()["credite_estimate"] == serviciu_film.estimeaza_credite_film(salvata)

    film = asteapta_job(client, raspuns.json()["job"])
    assert film["tip"] == "film" and film["stare"] == "gata" and film["video"].endswith("/clip.mp4")
    assert sorted(c["keyframes"]["start"]["url"] for c in video_fals) == sorted(ids_imagini.values())
    assert {c["prompt"] for c in video_fals} == {"prompt 0", "prompt 1", "prompt 2"}
    assert all(c["withSoundEffects"] is False and c["aspectRatio"] == "9:16" for c in video_fals)


def test_film_cere_storyboard_valid(client: TestClient, magnific_fals: list, video_fals: list, piesa_id: str) -> None:
    salvata = idee_salvata(piesa_id)
    alta = idee_salvata(piesa_id)
    storyboard_alta = asteapta_job(client, client.post("/genereaza", json={"idee_id": alta.idee.idee_id}).json()["job"])

    def film(**extra) -> int:
        return client.post("/genereaza", json={"idee_id": salvata.idee.idee_id, "etapa": "film", **extra}).status_code

    assert film() == 400  # fără storyboard_job
    assert film(storyboard_job="j_lipsa") == 404
    assert film(storyboard_job=storyboard_alta["job"]) == 400  # storyboard-ul altei idei
    assert video_fals == []


def test_durata_video_dupa_taieturi(piesa_id: str) -> None:
    from app.models.idei import Cadru
    from app.services import film

    salvata = idee_salvata(piesa_id, planuri=3)
    # planul 1: o tăietură de 3 s; planul 2: 6,5 s; planul 3: 10,5 s (ultima, cu tranziție)
    cadre = [Cadru(de_la=0, pana_la=3, plan=1), Cadru(de_la=3, pana_la=9.5, plan=2), Cadru(de_la=9.5, pana_la=20, plan=3)]
    salvata = salvata.model_copy(update={"idee": salvata.idee.model_copy(update={"cadre": cadre})})

    assert film.durate_video(salvata) == {1: 5, 2: 7, 3: 11}
    assert film.estimeaza_credite_film(salvata) == round(23 * setari().cost_credite_video / 5)


def test_film_foloseste_prompturile_aprobate(client: TestClient, magnific_fals: list, video_fals: list, piesa_id: str) -> None:
    import json as _json

    salvata = idee_salvata(piesa_id, planuri=2)
    storyboard = asteapta_job(client, client.post("/genereaza", json={"idee_id": salvata.idee.idee_id}).json()["job"])
    (setari().dir_output / storyboard["job"] / "prompturi_video.json").write_text(_json.dumps(["aprobat 1", "aprobat 2"]))

    job = client.post(
        "/genereaza", json={"idee_id": salvata.idee.idee_id, "etapa": "film", "storyboard_job": storyboard["job"]}
    ).json()["job"]
    asteapta_job(client, job)

    assert {c["prompt"] for c in video_fals} == {"aprobat 1", "aprobat 2"}
