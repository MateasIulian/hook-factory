import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import setari
from app.models.control import RaportControl
from app.models.idei import Cadru, Fragment, Idee, IdeeSalvata, Plan
from app.models.piesa import AnalizaAudio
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

    def genereaza(
        prompt: str, destinatie: Path, referinta: str | None = None, *, referinte: list[str] | None = None, **_: str
    ) -> tuple[str, Path]:
        cale = destinatie.with_suffix(".jpg")
        cale.write_bytes(b"img")
        generate.append((cale.name, referinta or (referinte[0] if referinte else None)))
        return f"c_{len(generate)}", cale

    monkeypatch.setattr(magnific, "genereaza_imagine", genereaza)
    monkeypatch.setattr(magnific, "sold_credite", lambda: 10_000)
    monkeypatch.setattr(magnific, "cost_real", lambda ids: 65 * len(ids))
    monkeypatch.setattr(generare, "monteaza_idee", lambda salvata, imagini, iesire: iesire)
    monkeypatch.setattr(setari(), "dir_output", setari().dir_piese.parent / "output")
    return generate


@pytest.fixture
def piesa_id() -> str:
    piesa = stocare.creeaza_piesa(b"mp3", "x")
    beaturi = [round(0.5 * i, 3) for i in range(1, 120)]  # 120 BPM
    stocare.salveaza_analiza(piesa, AnalizaAudio(durata=60, bpm=120, beaturi=beaturi, pas_energie=0.5, energie=[0.5] * 120))
    return piesa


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


def test_storyboard_erou_dupa_ghid(magnific_fals: list, piesa_id: str, tmp_path: Path, monkeypatch) -> None:
    from app.models.idei import Regie
    from app.services.prompturi_imagini import PrompturiImagine

    salvata = idee_salvata(piesa_id, planuri=3).model_copy(update={"regie": Regie(variante_imagine=2, personaj_ghid=True)})
    assert generare.estimeaza_credite(salvata) == (3 * 2 + 2) * 65 + 145  # 2 fotografii + foaia + 2 variante pe plan

    foi: list[list[str]] = []

    def sheet(imagini: list[str], destinatie: Path) -> tuple[str, Path]:
        foi.append(imagini)
        cale = destinatie.with_suffix(".jpg")
        cale.write_bytes(b"sheet")
        return "foaia", cale

    monkeypatch.setattr(magnific, "genereaza_character_sheet", sheet)
    monkeypatch.setattr(generare, "prompturi_imagine", lambda s, f: PrompturiImagine(personaj="a woman", planuri=["a", "b", "c"]))
    monkeypatch.setattr(generare, "alege_personaj", lambda s, variante, f: 2)
    monkeypatch.setattr(generare, "alege_variante", lambda s, variante, ref, f: {1: 2, 2: 1, 3: 2})
    ids: dict[int, str] = {}

    _, imagini = generare.genereaza_storyboard(salvata, tmp_path / "job", lambda p, e: None, [], ids)

    personaje = [n for n, _ in magnific_fals if n.startswith("personaj")]
    assert sorted(personaje) == ["personaj_v1.jpg", "personaj_v2.jpg"]
    foto = stocare.citeste_personaj(piesa_id, salvata.idee.idee_id)
    assert foi == [[foto[0]]]  # foaia se face din fotografia aleasă
    assert all(ref == foto[0] for n, ref in magnific_fals if n.startswith("plan_"))  # imaginea 1 = fotografia
    assert len([n for n, _ in magnific_fals if n.startswith("plan_")]) == 6
    assert [i.name for i in imagini] == ["plan_01.jpg", "plan_02.jpg", "plan_03.jpg"]
    assert (tmp_path / "job" / "personaj_sheet.jpg").is_file()
    assert len(set(ids.values())) == 3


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
    assert set(stare) == {"job", "idee_id", "tip", "stare", "progres", "etapa", "video", "imagini", "cost_credite", "eroare",
                         "video_url", "imagini_url"}  # v5.8: URL-urile complete, adăugate
    assert stare["tip"] == "storyboard"
    assert stare["imagini"] == [f"/output/{corp['job']}/plan_0{i}.jpg" for i in (1, 2, 3, 4)]
    assert stare["stare"] == "gata" and stare["progres"] == 100
    assert stare["video"] == f"/output/{corp['job']}/clip.mp4"
    assert stare["video_url"] == f"http://testserver/output/{corp['job']}/clip.mp4"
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
    monkeypatch.setattr(film, "monteaza_idee", lambda salvata, surse, iesire, ambianta=(): iesire)
    monkeypatch.setattr(film, "durata_video", lambda cale: 6.0)
    monkeypatch.setattr(film, "controleaza", lambda *argumente: RaportControl(planuri=[]))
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


def salvata_cu_planuri(piesa_id: str, miscari: list[str], cadre: list[tuple[float, float]], moment: float | None):
    from app.models.idei import Cadru, Plan

    salvata = idee_salvata(piesa_id, planuri=len(miscari))
    idee = salvata.idee.model_copy(update={
        "planuri": [Plan(descriere=f"scena {i}", miscare=m) for i, m in enumerate(miscari)],
        "cadre": [Cadru(de_la=a, pana_la=b, plan=i + 1) for i, (a, b) in enumerate(cadre)],
    })
    fragment = salvata.fragment.model_copy(update={"moment_cheie": moment})
    return salvata.model_copy(update={"idee": idee, "fragment": fragment})


def test_modelul_si_durata_pe_plan(piesa_id: str) -> None:
    from app.services import film

    salvata = salvata_cu_planuri(
        piesa_id,
        ["ea întoarce capul", "camera în mână urmărește lateral, el râde", "ea zâmbește", "camera pe gimbal face un arc în jurul lor"],
        [(0, 3), (3, 9.5), (9.5, 15), (15, 20)],
        moment=9.5,  # momentul-cheie: planul 3
    )

    modele = {n: m.slug for n, m in film.modele_planuri(salvata).items()}
    assert modele[3] == "bytedance-seedance-pro-2.5"  # momentul-cheie
    assert [n for n, slug in modele.items() if "seedance" in slug] == [3, 4] or \
        [n for n, slug in modele.items() if "seedance" in slug] == [2, 3]  # + cel mult un plan spectaculos
    assert sum("seedance" in s for s in modele.values()) == 2 and modele[1] == "google-veo3_1"

    durate = film.durate_video(salvata)
    assert durate[1] == 6  # Veo: 3 s cerute → cea mai scurtă durată permisă ≥ 5 s
    assert durate[3] == 6  # Seedance: 5,5 s + tranziție → 6 s
    estimare = film.estimeaza_credite_film(salvata)
    assert estimare == sum(durate[n] * film.modele_planuri(salvata)[n].cost_pe_secunda for n in durate)


def test_fara_moment_cheie_totul_pe_veo_dar_planul_prea_lung_pe_seedance(piesa_id: str) -> None:
    from app.services import film

    salvata = salvata_cu_planuri(piesa_id, ["ea merge", "el râde", "ea se oprește"], [(0, 6), (6, 10), (10, 20)], moment=None)
    modele = {n: m.slug for n, m in film.modele_planuri(salvata).items()}
    assert modele == {1: "google-veo3_1", 2: "google-veo3_1", 3: "bytedance-seedance-pro-2.5"}  # 10 s > 8 s
    assert film.durate_video(salvata) == {1: 6, 2: 6, 3: 10}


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


def test_seedance_primeste_fotografia_si_foaia_personajului(piesa_id: str, tmp_path: Path) -> None:
    from app.models.idei import Regie
    from app.services import film

    regie = Regie(personaj_ghid=True, modele_video={1: "seedance-2.5-1080p", 2: "veo-3.1-1080p"})
    salvata = idee_salvata(piesa_id, planuri=2).model_copy(update={"regie": regie})
    for tip, ident in (("personaj", "foto_1"), ("sheet", "foaia_1")):
        (tmp_path / f"{tip}.jpg").write_bytes(b"img")
        stocare.salveaza_personaj(piesa_id, salvata.idee.idee_id, ident, tmp_path / f"{tip}.jpg", tip)

    seedance = film.parametri_plan(salvata, 1, "p", "start_1")
    veo = film.parametri_plan(salvata, 2, "p", "start_2")

    assert seedance["resolution"] == "1080p" and seedance["slug"] == "bytedance-seedance-pro-2.5"
    assert [r["url"] for r in seedance["references"]] == ["start_1", "creation:foto_1", "creation:foaia_1"]
    assert veo["slug"] == "google-veo3_1" and veo["resolution"] == "1080p" and "references" not in veo



def test_storyboard_film_legat_genereaza_imaginile_cheie(magnific_fals: list, piesa_id: str, tmp_path: Path, monkeypatch) -> None:
    import json as _json

    from app.models.idei import Regie
    from app.services import inlantuire

    regie = Regie(variante_imagine=2, personaj_ghid=True, inlantuit=True, chei=["k0", "k1", "k2", "k3"])
    salvata = idee_salvata(piesa_id, planuri=3).model_copy(update={"regie": regie})
    for tip in ("personaj", "sheet"):
        (tmp_path / f"{tip}.jpg").write_bytes(b"img")
        stocare.salveaza_personaj(piesa_id, salvata.idee.idee_id, f"{tip}_id", tmp_path / f"{tip}.jpg", tip)
    assert generare.estimeaza_credite(salvata) == 4 * 2 * 65  # personajul există deja
    monkeypatch.setattr(inlantuire, "alege_variante", lambda s, variante, ref, f, d: {1: 2, 2: 1, 3: 1, 4: 2})
    ids: dict[int, str] = {}

    _, imagini = generare.genereaza_storyboard(salvata, tmp_path / "job", lambda p, e: None, [], ids)

    assert [i.name for i in imagini] == ["cheie_0.jpg", "cheie_1.jpg", "cheie_2.jpg", "cheie_3.jpg"]
    assert all(ref == "personaj_id" for n, ref in magnific_fals)  # imaginea 1 = fotografia personajului
    chei = {int(k): v for k, v in _json.loads((tmp_path / "job" / "chei.json").read_text()).items()}
    assert len(set(chei.values())) == 4 and ids == {1: chei[0], 2: chei[1], 3: chei[2]}  # cadrul n pornește din K(n-1)


def test_film_legat_inlantuie_cadrele_si_se_opreste_la_defect(
    magnific_fals: list, video_fals: list, piesa_id: str, tmp_path: Path, monkeypatch
) -> None:
    import json as _json

    from app.models.control import Defect, VerdictPlan
    from app.models.idei import Regie, Sunet
    from app.models.job import Job
    from app.services import film

    regie = Regie(inlantuit=True, chei=["k0", "k1", "k2", "k3"], max_taietura=8.0,
                  modele_video={n: "veo-3.1-1080p" for n in (1, 2, 3)},
                  sunete=[Sunet(prompt="rain", durata=10, de_la=0, pana_la=10)])
    salvata = idee_salvata(piesa_id, planuri=3).model_copy(update={"regie": regie})
    sb = setari().dir_output / "j_sb"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "chei.json").write_text(_json.dumps({str(k): f"K{k}" for k in range(4)}))
    storyboard = Job(job="j_sb", idee_id=salvata.idee.idee_id, stare="gata", progres=100, etapa="gata",
                     credite_estimate=0, pornit_la=0)
    monkeypatch.setattr(magnific, "genereaza_sfx", lambda p, d, dest: ("s_1", dest.with_suffix(".mp3")))
    defect = {2}
    monkeypatch.setattr(film, "controleaza_cadru", lambda s, n, *a: VerdictPlan(
        plan=n, defecte=[Defect(tip="maini_degete", cadru="2", descriere="degete", vizibil=True)] if n in defect else [],
        in_imaginea_de_start=False, regenerare=n in defect, prompt_corectat=""))
    ids: dict[int, str] = {}

    with pytest.raises(film.OprireLaControl, match="Cadrul 2"):
        film.genereaza_film_legat(salvata, storyboard, tmp_path / "film", lambda p, e: None, [], ids)
    assert len(video_fals) == 2  # cadrul 3 nu pornește după un defect la cadrul 2
    unu, doi = video_fals
    assert unu["keyframes"] == {"start": {"type": "image", "url": "K0"}, "end": {"type": "image", "url": "K1"}}
    assert doi["keyframes"] == {"start": {"type": "image", "url": ids[1], "frame": "end"}, "end": {"type": "image", "url": "K2"}}
    assert unu["resolution"] == "1080p" and unu["slug"] == "google-veo3_1"


def test_regenerarea_unor_chei_le_pastreaza_pe_celelalte(magnific_fals: list, piesa_id: str, tmp_path: Path, monkeypatch) -> None:
    import json as _json

    from app.models.idei import Regie
    from app.models.job import Job
    from app.services import inlantuire

    regie = Regie(variante_imagine=2, personaj_ghid=True, inlantuit=True, chei=["k0", "k1", "k2", "k3"])
    salvata = idee_salvata(piesa_id, planuri=3).model_copy(update={"regie": regie})
    stocare.salveaza_idee(salvata)
    for tip in ("personaj", "sheet"):
        (tmp_path / f"{tip}.jpg").write_bytes(b"img")
        stocare.salveaza_personaj(piesa_id, salvata.idee.idee_id, f"{tip}_id", tmp_path / f"{tip}.jpg", tip)
    folder = setari().dir_output / "j_chei"
    folder.mkdir(parents=True, exist_ok=True)
    for k in range(4):
        (folder / f"cheie_{k}.jpg").write_bytes(b"vechi")
    (folder / "chei.json").write_text(_json.dumps({str(k): f"vechi_{k}" for k in range(4)}))
    joburi.salveaza(Job(job="j_chei", idee_id=salvata.idee.idee_id, stare="gata", progres=100, etapa="gata",
                        credite_estimate=0, pornit_la=0))
    monkeypatch.setattr(inlantuire, "alege_variante", lambda s, variante, ref, f, d: {1: 2, 2: 1})

    inlantuire.regenereaza_chei("j_chei", [0, 2])

    chei = inlantuire.citeste_chei(folder)
    assert chei[1] == "vechi_1" and chei[3] == "vechi_3"  # neatinse
    assert chei[0] != "vechi_0" and chei[2] != "vechi_2"
    assert (folder / "cheie_0.jpg").read_bytes() == b"img" and (folder / "vechi" / "cheie_0.jpg").read_bytes() == b"vechi"
    assert (folder / "cheie_1.jpg").read_bytes() == b"vechi"
    assert joburi.citeste("j_chei").planuri_ids == {1: chei[0], 2: chei[1], 3: chei[2]}


def test_ugc_doar_veo_si_fara_slow_motion(piesa_id: str) -> None:
    from app.services import film
    from app.services.prompturi_imagini import cerere_prompturi_video

    salvata = idee_salvata(piesa_id, planuri=3, format="ugc")
    assert {m.slug for m in film.modele_planuri(salvata).values()} == {"google-veo3_1"}
    assert "slow-motion" not in cerere_prompturi_video(salvata)
