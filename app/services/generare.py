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
from app.services.prompturi_imagini import prompt_cadru, prompt_personaj

log = logging.getLogger(__name__)

Raporteaza = Callable[[int, str], None]  # (progres 0–100, etapa)


class EroareGenerare(Exception):
    """Generarea clipului nu poate continua."""


def estimeaza_credite(salvata: IdeeSalvata) -> int:
    """Câte o imagine pe cadru, plus personajul dacă nu e deja generat pentru idee."""
    personaj_nou = stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id) is None
    return (len(salvata.idee.cadre) + personaj_nou) * setari().cost_credite_imagine


def genereaza_clip(salvata: IdeeSalvata, folder: Path, raporteaza: Raporteaza, identificatori: list[str]) -> Path:
    """Rulează tot fluxul și întoarce calea clipului. `identificatori` se completează pe parcurs (pentru cost)."""
    folder.mkdir(parents=True, exist_ok=True)

    raporteaza(2, "verific creditele")
    necesar = estimeaza_credite(salvata)
    if (sold := magnific.sold_credite()) < necesar:
        raise EroareGenerare(f"Credite insuficiente: {sold} disponibile, {necesar} necesare.")

    raporteaza(5, "generez personajul")
    personaj = obtine_personaj(salvata, folder, identificatori)

    imagini = genereaza_cadre(salvata, folder, personaj, raporteaza, identificatori)

    raporteaza(80, "montaj")
    return monteaza_idee(salvata, imagini, folder / "clip.mp4")


def obtine_personaj(salvata: IdeeSalvata, folder: Path, identificatori: list[str]) -> str:
    """Personajul ideii: refolosit dacă a mai fost generat, altfel generat acum (și reținut)."""
    imagine = folder / "personaj.png"
    if existent := stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id):
        identificator, sursa = existent
        shutil.copyfile(sursa, imagine)
        log.info("Refolosesc personajul %s pentru %s", identificator, salvata.idee.idee_id)
        return identificator

    identificator = magnific.genereaza_imagine(prompt_personaj(salvata), imagine)
    identificatori.append(identificator)
    stocare.salveaza_personaj(salvata.piesa_id, salvata.idee.idee_id, identificator, imagine)
    return identificator


def genereaza_cadre(
    salvata: IdeeSalvata, folder: Path, personaj: str, raporteaza: Raporteaza, identificatori: list[str]
) -> list[Path]:
    cadre = salvata.idee.cadre
    imagini = [folder / f"cadru_{i:02d}.png" for i in range(1, len(cadre) + 1)]
    raporteaza(20, f"generez cadrele 0/{len(cadre)}")

    with ThreadPoolExecutor(max_workers=setari().imagini_in_paralel) as executor:
        viitoare = {
            executor.submit(magnific.genereaza_imagine, prompt_cadru(salvata, cadru), imagine, personaj): imagine
            for cadru, imagine in zip(cadre, imagini, strict=True)
        }
        erori = []
        for gata, viitor in enumerate(as_completed(viitoare), start=1):
            try:
                identificatori.append(viitor.result())
            except Exception as exc:  # restul imaginilor continuă; costul lor se contorizează
                erori.append(f"{viitoare[viitor].name}: {exc}")
            raporteaza(20 + 60 * gata // len(cadre), f"generez cadrele {gata}/{len(cadre)}")

    if erori:
        raise EroareGenerare("; ".join(erori))
    return imagini
