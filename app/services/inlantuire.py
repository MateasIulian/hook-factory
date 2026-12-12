"""Filmul legat (regia „erou”): cadre lungi înlănțuite, fiecare cu un cadru de start și unul de final.

Imaginile-cheie K0..Kn se generează întâi (câte `variante_imagine`, controlul de calitate o alege pe cea mai bună):
K0 e startul cadrului 1, Ki e finalul cadrului i. La film, cadrul i pornește din ultimul frame al video-ului
cadrului i-1 (Veo 3.1: `keyframes.start` cu `frame: "end"`) și se termină pe Ki, deci tăieturile se lipesc exact.
"""

import json
import logging
import shutil
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.idei import IdeeSalvata
from app.services import magnific, stocare
from app.services.control_calitate import alege_variante
from app.services.generare import (
    EroareGenerare,
    Raporteaza,
    Sarcina,
    ruleaza_in_paralel,
    salveaza_variante,
)
from app.services.prompturi_imagini import prompt_plan_ghid

log = logging.getLogger(__name__)

FISIER_CHEI = "chei.json"


def referinte_ghid(salvata: IdeeSalvata) -> list[str]:
    """Fotografia personajului și foaia lui (identificatori Magnific), referințele imaginilor-cheie."""
    gasite = [stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id, tip) for tip in ("personaj", "sheet")]
    if not all(gasite):
        raise EroareGenerare(f"Ideea {salvata.idee.idee_id} nu are fotografia și foaia personajului.")
    return [g[0] for g in gasite]


def estimeaza_chei(salvata: IdeeSalvata) -> int:
    return len(salvata.regie.chei) * max(1, salvata.regie.variante_imagine) * setari().cost_credite_imagine


def genereaza_chei(
    salvata: IdeeSalvata, folder: Path, raporteaza: Raporteaza, identificatori: list[str]
) -> list[Path]:
    """Imaginile-cheie K0..Kn, cu variante alese de controlul de calitate. Întoarce `cheie_K.jpg`, în ordine;
    identificatorii aleși rămân în `chei.json` (cheia → creația), pentru film."""
    chei, variante = salvata.regie.chei, max(1, salvata.regie.variante_imagine)
    referinte = referinte_ghid(salvata)
    sarcini: dict[tuple[int, int], Sarcina] = {
        (k, v): partial(magnific.genereaza_imagine, prompt_plan_ghid(scena), folder / f"cheie_{k}_v{v}", referinte=referinte)
        for k, scena in enumerate(chei)
        for v in range(1, variante + 1)
    }
    ids: dict[tuple[int, int], str] = {}
    imagini = ruleaza_in_paralel(
        sarcini, setari().imagini_simultan_total, raporteaza, "generez imaginile-cheie", identificatori, ids, (10, 70)
    )
    salveaza_variante(folder, {(k + 1, v): i for (k, v), i in ids.items()})  # în variante.json, cheia K = „K+1”

    raporteaza(72, "aleg variantele")
    referinta = next(iter(sorted(folder.glob("personaj.*"))), None)
    descrieri = {k + 1: f"K{k} ({rol_cheie(k)}): {scena}" for k, scena in enumerate(chei)}
    alese = alege_variante(
        salvata, {k + 1: [imagini[(k, v)] for v in range(1, variante + 1)] for k in range(len(chei))},
        referinta, folder, descrieri,
    )
    rezultat, alesi = [], {}
    for k in range(len(chei)):
        v = alese[k + 1]
        sursa = imagini[(k, v)]
        rezultat.append(folder / f"cheie_{k}{sursa.suffix}")
        shutil.copyfile(sursa, rezultat[-1])
        alesi[k] = ids[(k, v)]
    (folder / FISIER_CHEI).write_text(json.dumps(alesi, indent=2), encoding="utf-8")
    return rezultat


def rol_cheie(k: int) -> str:
    return "startul cadrului 1" if k == 0 else f"finalul cadrului {k}, startul cadrului {k + 1}"


def citeste_chei(folder: Path) -> dict[int, str]:
    return {int(k): v for k, v in json.loads((folder / FISIER_CHEI).read_text("utf-8")).items()}
