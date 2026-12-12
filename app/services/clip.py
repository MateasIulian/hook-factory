"""Legătura dintre o idee salvată și montaj: cadre + imagini → clip mp4."""

import logging
from pathlib import Path

from app.models.idei import Cadru, IdeeSalvata
from app.models.montaj import CadruMontaj
from app.services import stocare
from app.services.grafica import genereaza_placeholder
from app.services.montaj import EroareMontaj, monteaza
from app.services.presete import preset_pentru

log = logging.getLogger(__name__)


DURATA_PLAN = 5.0  # secunde: lungimea unui video generat pe plan


def momente_in_plan(cadre: list[Cadru], durata_plan: float = DURATA_PLAN) -> list[float]:
    """De unde începe fiecare tăietură în video-ul planului ei.

    Tăieturile aceluiași plan iau momente diferite, întinse pe cele `durata_plan` secunde
    (prima de la început, ultima spre final), ca ritmul rapid să nu repete același moment."""
    pe_plan: dict[int, list[int]] = {}
    for i, cadru in enumerate(cadre):
        pe_plan.setdefault(cadru.plan, []).append(i)
    momente = [0.0] * len(cadre)
    for indici in pe_plan.values():
        for k, i in enumerate(indici):
            loc_liber = max(durata_plan - (cadre[i].pana_la - cadre[i].de_la), 0.0)
            momente[i] = round(loc_liber * k / (len(indici) - 1), 3) if len(indici) > 1 else 0.0
    return momente


def cadre_din_idee(salvata: IdeeSalvata, imagini_planuri: list[Path]) -> list[CadruMontaj]:
    """Tăieturile montajului: fiecare ia sursa planului ei și momentul ei din plan."""
    idee = salvata.idee
    if len(imagini_planuri) != len(idee.planuri):
        raise EroareMontaj(f"{len(imagini_planuri)} imagini pentru {len(idee.planuri)} planuri.")
    return [
        CadruMontaj(imagine=imagini_planuri[c.plan - 1], de_la=c.de_la, pana_la=c.pana_la, inceput_sursa=moment)
        for c, moment in zip(idee.cadre, momente_in_plan(idee.cadre), strict=True)
    ]


def placeholdere_pentru(salvata: IdeeSalvata, folder: Path) -> list[Path]:
    """Câte o imagine de test pentru fiecare plan (fără generare)."""
    folder.mkdir(parents=True, exist_ok=True)
    font = preset_pentru(salvata.format).text.font
    return [
        genereaza_placeholder(i, plan.descriere, font, folder / f"plan_{i:02d}.png")
        for i, plan in enumerate(salvata.idee.planuri, start=1)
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
