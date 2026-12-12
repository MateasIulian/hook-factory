"""Generarea unui clip: personaj → cadre (cu personajul ca referință) → montaj."""

import logging
import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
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


def genereaza_storyboard(
    salvata: IdeeSalvata, folder: Path, raporteaza: Raporteaza, identificatori: list[str]
) -> tuple[Path, list[Path]]:
    """Storyboard-ul: personaj + câte o imagine pe plan + clipul de previzualizare montat din ele.

    Întoarce (clipul, imaginile planurilor). `identificatori` se completează pe parcurs (pentru cost)."""
    folder.mkdir(parents=True, exist_ok=True)

    raporteaza(2, "verific creditele")
    necesar = estimeaza_credite(salvata)
    if (sold := magnific.sold_credite()) < necesar:
        raise EroareGenerare(f"Credite insuficiente: {sold} disponibile, {necesar} necesare.")

    raporteaza(5, "generez personajul")
    personaj = obtine_personaj(salvata, folder, identificatori)

    imagini = genereaza_planuri(salvata, folder, personaj, raporteaza, identificatori)

    raporteaza(80, "montaj")
    return monteaza_idee(salvata, imagini, folder / "clip.mp4"), imagini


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
    salvata: IdeeSalvata, folder: Path, personaj: str, raporteaza: Raporteaza, identificatori: list[str]
) -> list[Path]:
    """Toate planurile în paralel (până la `imagini_in_paralel`), cu personajul ca referință."""
    planuri = salvata.idee.planuri
    imagini: list[Path | None] = [None] * len(planuri)
    raporteaza(20, f"generez planurile 0/{len(planuri)}")

    with ThreadPoolExecutor(max_workers=setari().imagini_in_paralel) as executor:
        viitoare = {
            executor.submit(magnific.genereaza_imagine, prompt_plan(salvata, plan), folder / f"plan_{i:02d}", personaj): i
            for i, plan in enumerate(planuri, start=1)
        }
        erori = []
        for gata, viitor in enumerate(as_completed(viitoare), start=1):
            numar = viitoare[viitor]
            try:
                identificator, imagini[numar - 1] = viitor.result()
                identificatori.append(identificator)
            except Exception as exc:  # restul imaginilor continuă; costul lor se contorizează
                erori.append(f"planul {numar}: {exc}")
            raporteaza(20 + 60 * gata // len(planuri), f"generez planurile {gata}/{len(planuri)}")

    if erori:
        raise EroareGenerare("; ".join(erori))
    return [imagine for imagine in imagini if imagine is not None]
