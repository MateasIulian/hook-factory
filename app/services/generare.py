"""Generarea unui clip: personaj → cadre (cu personajul ca referință) → montaj."""

import json
import logging
import shutil
from collections.abc import Callable, Hashable
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.idei import IdeeSalvata
from app.services import magnific, stocare
from app.services.claude import cere_structurat
from app.services.clip import monteaza_idee
from app.services.control_calitate import alege_personaj, alege_variante
from app.services.prompturi_imagini import (
    FORMAT_PERSONAJ_GHID,
    MODEL_PERSONAJ_GHID,
    SISTEM_IMAGINI,
    SISTEM_IMAGINI_UGC,
    PrompturiImagine,
    cerere_prompturi_imagine,
    prompt_personaj,
    prompt_personaj_foto,
    prompt_plan,
    prompt_plan_ghid,
    prompt_plan_ghid_ugc,
)

log = logging.getLogger(__name__)

Raporteaza = Callable[[int, str], None]  # (progres 0–100, etapa)


class EroareGenerare(Exception):
    """Generarea clipului nu poate continua."""


def estimeaza_credite(salvata: IdeeSalvata) -> int:
    """Imaginile planurilor (câte `variante_imagine` pe plan), plus personajul dacă nu e deja generat
    (după ghid: 2 variante de fotografie și foaia personajului)."""
    s = setari()
    idee = salvata.idee.idee_id
    personaj_nou = stocare.citeste_personaj(salvata.piesa_id, idee) is None
    imagini = len(salvata.regie.chei if salvata.regie.inlantuit else salvata.idee.planuri) * variante_pe_plan(salvata)
    if not salvata.regie.personaj_ghid:
        return (imagini + personaj_nou) * s.cost_credite_imagine
    sheet_nou = stocare.citeste_personaj(salvata.piesa_id, idee, "sheet") is None
    return (imagini + VARIANTE_PERSONAJ_GHID * personaj_nou) * s.cost_credite_imagine + sheet_nou * s.cost_credite_sheet


def variante_pe_plan(salvata: IdeeSalvata) -> int:
    return max(1, salvata.regie.variante_imagine)


Sarcina = Callable[[], tuple[str, Path]]  # o generare: întoarce (identificatorul creației, fișierul descărcat)


def genereaza_storyboard(
    salvata: IdeeSalvata,
    folder: Path,
    raporteaza: Raporteaza,
    identificatori: list[str],
    ids_planuri: dict[int, str],
) -> tuple[Path, list[Path]]:
    """Storyboard-ul: personaj + câte o imagine pe plan + clipul de previzualizare montat din ele.

    Întoarce (clipul, imaginile planurilor). `identificatori` (pentru cost) și `ids_planuri`
    (plan → creație, pentru etapa film) se completează pe parcurs."""
    folder.mkdir(parents=True, exist_ok=True)

    raporteaza(2, "verific creditele")
    necesar = estimeaza_credite(salvata)
    if (sold := magnific.sold_credite()) < necesar:
        raise EroareGenerare(f"Credite insuficiente: {sold} disponibile, {necesar} necesare.")

    raporteaza(5, "generez personajul")
    numere = list(range(1, len(salvata.idee.planuri) + 1))
    if salvata.regie.inlantuit:  # film legat: imaginile-cheie; previzualizarea arată startul fiecărui cadru
        from app.services.inlantuire import (  # import local: inlantuire importă generare
            citeste_chei,
            genereaza_chei,
        )

        obtine_personaj_ghid(salvata, folder, "", raporteaza, identificatori)  # deja generat: doar copiat lângă chei
        chei = genereaza_chei(salvata, folder, raporteaza, identificatori)
        ids_planuri.update({n: citeste_chei(folder)[n - 1] for n in numere})
        raporteaza(80, "montaj")
        ordonate = [chei[n - 1] for n in numere]
        return monteaza_idee(salvata, ordonate, folder / "clip.mp4"), chei
    if salvata.regie.personaj_ghid:
        prompturi = prompturi_imagine(salvata, folder)
        referinte = obtine_personaj_ghid(salvata, folder, prompturi.personaj, raporteaza, identificatori)
        plan_ghid = prompt_plan_ghid_ugc if salvata.format == "ugc" else prompt_plan_ghid
        texte = {n: plan_ghid(prompturi.planuri[n - 1]) for n in numere}
    else:
        referinte = [obtine_personaj(salvata, folder, identificatori)]
        texte = {n: prompt_plan(salvata, salvata.idee.planuri[n - 1]) for n in numere}
    imagini = genereaza_planuri(salvata, folder, referinte, texte, raporteaza, identificatori, ids_planuri)

    raporteaza(80, "montaj")
    ordonate = [imagini[n] for n in numere]
    return monteaza_idee(salvata, ordonate, folder / "clip.mp4"), ordonate


def obtine_personaj(salvata: IdeeSalvata, folder: Path, identificatori: list[str]) -> str:
    """Personajul ideii: refolosit dacă a mai fost generat, altfel generat acum (și reținut)."""
    if existent := stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id):
        identificator, sursa = existent
        shutil.copyfile(sursa, folder / f"personaj{sursa.suffix}")
        log.info("Refolosesc personajul %s pentru %s", identificator, salvata.idee.idee_id)
        return identificator

    identificator, imagine = magnific.genereaza_imagine(prompt_personaj(salvata), folder / "personaj")
    identificatori.append(identificator)
    stocare.salveaza_personaj(salvata.piesa_id, salvata.idee.idee_id, identificator, imagine)
    return identificator


VARIANTE_PERSONAJ_GHID = 2


def prompturi_imagine(salvata: IdeeSalvata, folder: Path, refa: bool = False) -> PrompturiImagine:
    """Prompturile de imagine în engleză (personajul și scena fiecărui plan), scrise o dată și păstrate
    în folderul storyboard-ului, ca să poată fi citite și refolosite. `refa`: după ce s-au schimbat planurile."""
    cale = folder / "prompturi_imagini.json"
    if cale.is_file() and not refa:
        return PrompturiImagine.model_validate_json(cale.read_text("utf-8"))
    sistem = SISTEM_IMAGINI_UGC if salvata.format == "ugc" else SISTEM_IMAGINI
    prompturi = cere_structurat(sistem, cerere_prompturi_imagine(salvata), PrompturiImagine)
    if len(prompturi.planuri) != len(salvata.idee.planuri):
        raise EroareGenerare(f"Prompturi de imagine: {len(prompturi.planuri)} pentru {len(salvata.idee.planuri)} planuri.")
    cale.write_text(prompturi.model_dump_json(indent=2), encoding="utf-8")
    return prompturi


def obtine_personaj_ghid(
    salvata: IdeeSalvata, folder: Path, descriere: str, raporteaza: Raporteaza, identificatori: list[str]
) -> list[str]:
    """Personajul după ghidul Magnific „Character Pipeline” (persoană obișnuită): două fotografii cu blitz,
    controlul de calitate o alege pe cea mai bună, apoi foaia de personaj din ea. Ambele se rețin pe idee.
    Întoarce referințele planurilor: [fotografia, foaia]."""
    piesa, idee = salvata.piesa_id, salvata.idee.idee_id
    if (foto := stocare.citeste_personaj(piesa, idee)) is None:
        sarcini: dict[int, Sarcina] = {
            k: partial(
                magnific.genereaza_imagine, prompt_personaj_foto(descriere), folder / f"personaj_v{k}",
                model=MODEL_PERSONAJ_GHID, format=FORMAT_PERSONAJ_GHID,
            )
            for k in range(1, VARIANTE_PERSONAJ_GHID + 1)
        }
        ids: dict[int, str] = {}
        imagini = ruleaza_in_paralel(sarcini, VARIANTE_PERSONAJ_GHID, raporteaza, "generez personajul", identificatori, ids, (5, 10))
        raporteaza(11, "aleg personajul")
        k = alege_personaj(salvata, [imagini[k] for k in sorted(imagini)], folder)
        stocare.salveaza_personaj(piesa, idee, ids[k], imagini[k])
        foto = (ids[k], imagini[k])
    shutil.copyfile(foto[1], folder / f"personaj{foto[1].suffix}")

    if (sheet := stocare.citeste_personaj(piesa, idee, "sheet")) is None:
        raporteaza(14, "foaia personajului")
        id_sheet, cale = magnific.genereaza_character_sheet([foto[0]], folder / "personaj_sheet")
        identificatori.append(id_sheet)
        stocare.salveaza_personaj(piesa, idee, id_sheet, cale, "sheet")
        sheet = (id_sheet, cale)
    elif not (folder / f"personaj_sheet{sheet[1].suffix}").is_file():
        shutil.copyfile(sheet[1], folder / f"personaj_sheet{sheet[1].suffix}")
    return [foto[0], sheet[0]]


def genereaza_planuri(
    salvata: IdeeSalvata,
    folder: Path,
    referinte: list[str],
    prompturi: dict[int, str],
    raporteaza: Raporteaza,
    identificatori: list[str],
    ids_planuri: dict[int, str],
) -> dict[int, Path]:
    """Imaginile planurilor din `prompturi` (plan → prompt), în paralel, cu `referinte` (personajul) ca referințe.

    Cu mai multe variante pe plan (`regie.variante_imagine`), controlul de calitate o alege pe cea mai bună;
    ea devine `plan_NN`, iar celelalte rămân ca `plan_NN_vK`."""
    variante = variante_pe_plan(salvata)
    numere = sorted(prompturi)
    if variante == 1:
        sarcini: dict[int, Sarcina] = {
            n: partial(magnific.genereaza_imagine, prompturi[n], folder / f"plan_{n:02d}", referinte=referinte)
            for n in numere
        }
        return ruleaza_in_paralel(
            sarcini, setari().imagini_in_paralel, raporteaza, "generez planurile", identificatori, ids_planuri
        )

    sarcini_variante: dict[tuple[int, int], Sarcina] = {
        (n, k): partial(magnific.genereaza_imagine, prompturi[n], folder / f"plan_{n:02d}_v{k}", referinte=referinte)
        for n in numere
        for k in range(1, variante + 1)
    }
    ids_variante: dict[tuple[int, int], str] = {}
    imagini = ruleaza_in_paralel(
        sarcini_variante, setari().imagini_simultan_total, raporteaza, "generez variantele", identificatori, ids_variante,
        (20, 70),
    )
    salveaza_variante(folder, ids_variante)
    raporteaza(72, "aleg variantele")
    referinta = next(iter(sorted(folder.glob("personaj.*"))), None)
    alese = alege_variante(salvata, {n: [imagini[(n, k)] for k in range(1, variante + 1)] for n in numere}, referinta, folder)
    rezultat: dict[int, Path] = {}
    for n in numere:
        sursa = imagini[(n, alese[n])]
        rezultat[n] = folder / f"plan_{n:02d}{sursa.suffix}"
        shutil.copyfile(sursa, rezultat[n])
        ids_planuri[n] = ids_variante[(n, alese[n])]
    return rezultat


FISIER_VARIANTE = "variante.json"


def salveaza_variante(folder: Path, ids: dict[tuple[int, int], str]) -> None:
    """Identificatorul fiecărei variante (plan → variantă → creație), ca omul să poată alege altă variantă."""
    cale = folder / FISIER_VARIANTE
    toate = json.loads(cale.read_text("utf-8")) if cale.is_file() else {}
    for (plan, varianta), identificator in ids.items():
        toate.setdefault(str(plan), {})[str(varianta)] = identificator
    cale.write_text(json.dumps(toate, indent=2), encoding="utf-8")


def alege_varianta(job_id: str, plan: int, varianta: int) -> Path:
    """Alegerea omului: varianta `varianta` devine imaginea planului (și primul cadru al video-ului)."""
    from app.services import joburi  # import local: joburi importă generare

    job = joburi.citeste(job_id)
    folder = joburi.dir_job(job_id)
    identificator = json.loads((folder / FISIER_VARIANTE).read_text("utf-8"))[str(plan)][str(varianta)]
    sursa = next(folder.glob(f"plan_{plan:02d}_v{varianta}.*"))
    for vechi in folder.glob(f"plan_{plan:02d}.*"):
        vechi.unlink()
    shutil.copyfile(sursa, folder / f"plan_{plan:02d}{sursa.suffix}")
    joburi.actualizeaza(job_id, planuri_ids={**job.planuri_ids, plan: identificator})
    return remonteaza_storyboard(job_id)


def remonteaza_storyboard(job_id: str) -> Path:
    """Clipul de previzualizare din imaginile actuale ale planurilor (fără credite)."""
    from app.services import joburi  # import local: joburi importă generare

    job = joburi.citeste(job_id)
    salvata = stocare.citeste_idee(job.idee_id)
    folder = joburi.dir_job(job_id)
    numar = len(salvata.idee.planuri)
    if salvata.regie.inlantuit:  # film legat: cheile K0..Kn; previzualizarea arată startul fiecărui cadru
        chei = [next(folder.glob(f"cheie_{k}.*")) for k in range(len(salvata.regie.chei))]
        clip = monteaza_idee(salvata, chei[:numar], folder / "clip.mp4")
        joburi.actualizeaza(job_id, imagini=[joburi.url_output(job_id, i) for i in chei])
        return clip
    imagini = [next(folder.glob(f"plan_{n:02d}.*")) for n in range(1, numar + 1)]
    clip = monteaza_idee(salvata, imagini, folder / "clip.mp4")
    joburi.actualizeaza(job_id, imagini=[joburi.url_output(job_id, i) for i in imagini])
    return clip


def regenereaza_planuri_storyboard(job_id: str, numere: list[int]) -> tuple[int, Path]:
    """Refă imaginile planurilor `numere` dintr-un storyboard, cu prompturile actuale și același personaj
    (cu variante și alegere automată, dacă ideea le cere). Imaginile vechi se mută în `vechi/`;
    dacă generarea eșuează, se pun la loc. Întoarce (creditele noi, clipul de previzualizare)."""
    from app.services import joburi  # import local: joburi importă generare

    job = joburi.citeste(job_id)
    salvata = stocare.citeste_idee(job.idee_id)
    folder = joburi.dir_job(job_id)
    piesa, idee = salvata.piesa_id, salvata.idee.idee_id
    if salvata.regie.personaj_ghid:
        prompturi = prompturi_imagine(salvata, folder, refa=True)
        referinte = [g[0] for tip in ("personaj", "sheet") if (g := stocare.citeste_personaj(piesa, idee, tip))]
        texte = {n: prompt_plan_ghid(prompturi.planuri[n - 1]) for n in numere}
    else:
        personaj = stocare.citeste_personaj(piesa, idee)
        referinte = [personaj[0]] if personaj else []
        texte = {n: prompt_plan(salvata, salvata.idee.planuri[n - 1]) for n in numere}
    if not referinte:
        raise EroareGenerare(f"{job_id}: ideea nu are personaj salvat.")

    arhiva = folder / "vechi"
    arhiva.mkdir(exist_ok=True)
    mutate = [f for n in numere for f in folder.glob(f"plan_{n:02d}*")]
    for f in mutate:
        f.rename(arhiva / f.name)
    noi: list[str] = []
    ids = dict(job.planuri_ids)
    try:
        genereaza_planuri(salvata, folder, referinte, texte, lambda p, e: log.info("%s: %s", job_id, e), noi, ids)
    except Exception:
        for f in mutate:
            (arhiva / f.name).rename(f)
        raise
    finally:
        cost = magnific.cost_real(noi) if noi else 0
        joburi.actualizeaza(
            job_id, identificatori=[*job.identificatori, *noi], cost_credite=(job.cost_credite or 0) + cost
        )
    joburi.actualizeaza(job_id, planuri_ids=ids)
    return cost, remonteaza_storyboard(job_id)


def ruleaza_in_paralel[K: Hashable](
    sarcini: dict[K, Sarcina],
    max_paralel: int,
    raporteaza: Raporteaza,
    eticheta: str,
    identificatori: list[str],
    ids: dict[K, str],
    progres: tuple[int, int] = (20, 80),
) -> dict[K, Path]:
    """Rulează generările în paralel; costul fiecărei generări reușite e reținut chiar dacă altele eșuează."""
    de_la, pana_la = progres
    rezultate: dict[K, Path] = {}
    erori = []
    raporteaza(de_la, f"{eticheta} 0/{len(sarcini)}")
    with ThreadPoolExecutor(max_workers=max_paralel) as executor:
        viitoare = {executor.submit(sarcina): numar for numar, sarcina in sarcini.items()}
        for gata, viitor in enumerate(as_completed(viitoare), start=1):
            numar = viitoare[viitor]
            try:
                identificator, rezultate[numar] = viitor.result()
                identificatori.append(identificator)
                ids[numar] = identificator
            except Exception as exc:
                if identificator := getattr(exc, "identificator", ""):  # plătit, dar nedescărcat: intră la cost
                    identificatori.append(identificator)
                erori.append(f"planul {numar}: {exc}")
            raporteaza(de_la + (pana_la - de_la) * gata // len(sarcini), f"{eticheta} {gata}/{len(sarcini)}")
    if erori:
        raise EroareGenerare("; ".join(erori))
    return rezultate
