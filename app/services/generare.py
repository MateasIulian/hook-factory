"""Generarea unui clip: personaj → cadre (cu personajul ca referință) → montaj."""

import logging
import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.idei import IdeeSalvata
from app.services import magnific, stocare
from app.services.clip import monteaza_idee
from app.services.prompturi_imagini import prompt_personaj, prompt_plan

log = logging.getLogger(__name__)

Raporteaza = Callable[[int, str], None]  # (progres 0–100, etapa)


class EroareGenerare(Exception):
    """Generarea clipului nu poate continua."""


def estimeaza_credite(salvata: IdeeSalvata) -> int:
    """Câte o imagine pe plan, plus personajul dacă nu e deja generat pentru idee."""
    personaj_nou = stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id) is None
    return (len(salvata.idee.planuri) + personaj_nou) * setari().cost_credite_imagine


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
    personaj = obtine_personaj(salvata, folder, identificatori)

    numere = list(range(1, len(salvata.idee.planuri) + 1))
    imagini = genereaza_planuri(salvata, folder, personaj, numere, raporteaza, identificatori, ids_planuri)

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


def genereaza_planuri(
    salvata: IdeeSalvata,
    folder: Path,
    personaj: str,
    numere: list[int],
    raporteaza: Raporteaza,
    identificatori: list[str],
    ids_planuri: dict[int, str],
) -> dict[int, Path]:
    """Imaginile planurilor `numere` (de la 1), în paralel, cu personajul ca referință."""
    planuri = salvata.idee.planuri
    sarcini: dict[int, Sarcina] = {
        n: partial(magnific.genereaza_imagine, prompt_plan(salvata, planuri[n - 1]), folder / f"plan_{n:02d}", personaj)
        for n in numere
    }
    return ruleaza_in_paralel(
        sarcini, setari().imagini_in_paralel, raporteaza, "generez planurile", identificatori, ids_planuri
    )


def ruleaza_in_paralel(
    sarcini: dict[int, Sarcina],
    max_paralel: int,
    raporteaza: Raporteaza,
    eticheta: str,
    identificatori: list[str],
    ids: dict[int, str],
    progres: tuple[int, int] = (20, 80),
) -> dict[int, Path]:
    """Rulează generările în paralel; costul fiecărei generări reușite e reținut chiar dacă altele eșuează."""
    de_la, pana_la = progres
    rezultate: dict[int, Path] = {}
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
