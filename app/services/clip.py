"""Legătura dintre o idee salvată și montaj: cadre + imagini → clip mp4."""

import logging
from pathlib import Path

from app.models.idei import IdeeSalvata
from app.models.montaj import CadruMontaj
from app.services import stocare
from app.services.grafica import genereaza_placeholder
from app.services.montaj import EroareMontaj, monteaza
from app.services.presete import preset_pentru

log = logging.getLogger(__name__)


def cadre_din_idee(salvata: IdeeSalvata, imagini: list[Path]) -> list[CadruMontaj]:
    cadre = salvata.idee.cadre
    if len(imagini) != len(cadre):
        raise EroareMontaj(f"{len(imagini)} imagini pentru {len(cadre)} cadre.")
    return [CadruMontaj(imagine=img, de_la=c.de_la, pana_la=c.pana_la) for c, img in zip(cadre, imagini, strict=True)]


def placeholdere_pentru(salvata: IdeeSalvata, folder: Path) -> list[Path]:
    """Câte o imagine de test pentru fiecare cadru (până vin imaginile Magnific)."""
    folder.mkdir(parents=True, exist_ok=True)
    font = preset_pentru(salvata.format).text.font
    return [
        genereaza_placeholder(i, cadru.descriere, font, folder / f"cadru_{i:02d}.png")
        for i, cadru in enumerate(salvata.idee.cadre, start=1)
    ]


def monteaza_idee(salvata: IdeeSalvata, imagini: list[Path], iesire: Path) -> Path:
    return monteaza(
        cadre=cadre_din_idee(salvata, imagini),
        texte=salvata.idee.text_ecran,
        audio=stocare.cale_audio(salvata.piesa_id),
        start_audio=salvata.fragment.start,
        durata=float(salvata.durata),
        preset=preset_pentru(salvata.format),
        iesire=iesire,
    )
