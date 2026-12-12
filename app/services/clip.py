"""Legătura dintre o idee salvată și montaj: cadre + surse (imagini sau video-uri) → clip mp4."""

import logging
from pathlib import Path

from app.models.idei import Cadru, IdeeSalvata
from app.models.montaj import CadruMontaj, PistaAmbianta
from app.services import stocare
from app.services.grafica import genereaza_placeholder
from app.services.miscare_video import PAS, ferestre_cu_miscare, miscare
from app.services.montaj import EroareMontaj, este_video, monteaza
from app.services.presete import preset_pentru

log = logging.getLogger(__name__)


def lungimi_pe_plan(cadre: list[Cadru]) -> dict[int, list[float]]:
    """Lungimile tăieturilor fiecărui plan, în ordinea din clip."""
    pe_plan: dict[int, list[float]] = {}
    for cadru in cadre:
        pe_plan.setdefault(cadru.plan, []).append(cadru.pana_la - cadru.de_la)
    return pe_plan


def momente_in_plan(cadre: list[Cadru], miscari: dict[int, list[float]] | None = None) -> list[float]:
    """De unde începe fiecare tăietură în video-ul planului ei.

    Tăieturile aceluiași plan iau ferestre care nu se suprapun, în ordinea din clip (același moment
    nu apare de două ori). Cu `miscari` (mișcarea fiecărui video), ferestrele sunt cele cu cea mai multă
    mișcare; fără, sunt consecutive de la începutul video-ului. Dacă tăieturile nu încap în video,
    ferestrele se întind pe tot video-ul (se suprapun cât mai puțin)."""
    momente = [0.0] * len(cadre)
    indici: dict[int, list[int]] = {}
    for i, cadru in enumerate(cadre):
        indici.setdefault(cadru.plan, []).append(i)
    for plan, lungimi in lungimi_pe_plan(cadre).items():
        video = (miscari or {}).get(plan)
        alese = ferestre_cu_miscare(video, lungimi) if video else None
        if alese is None:
            alese = _intinse(lungimi, len(video) * PAS if video else None)
        for i, moment in zip(indici[plan], alese, strict=True):
            momente[i] = moment
    return momente


def _intinse(lungimi: list[float], durata_video: float | None) -> list[float]:
    """Ferestre consecutive de la 0; dacă nu încap în `durata_video`, întinse pe tot video-ul."""
    starturi, t = [], 0.0
    for lungime in lungimi:
        starturi.append(round(t, 3))
        t += lungime
    if durata_video is None or t <= durata_video or len(lungimi) == 1:
        return starturi
    log.warning("Tăieturile unui plan (%.1f s) nu încap în video (%.1f s); se vor suprapune.", t, durata_video)
    return [round(max(durata_video - lungime, 0.0) * k / (len(lungimi) - 1), 3) for k, lungime in enumerate(lungimi)]


def miscari_surse(surse: list[Path]) -> dict[int, list[float]]:
    """Mișcarea fiecărui video-sursă (planul n = surse[n-1]); imaginile nu au."""
    return {n: miscare(cale) for n, cale in enumerate(surse, start=1) if este_video(cale)}


PRAG_NEGRU = 0.25  # secunde: un final negru mai scurt nu merită; ultimul cadru se ține până la capăt


def cadre_din_idee(salvata: IdeeSalvata, surse: list[Path]) -> list[CadruMontaj]:
    """Tăieturile montajului: fiecare ia sursa planului ei și, la video, momentul ei din plan.

    Dacă imaginea s-ar termina cu cel mult PRAG_NEGRU înainte de final, ultima tăietură se prelungește
    (ultimul cadru rămâne pe ecran), ca titlul să stea peste imagine, nu pe negru."""
    idee = salvata.idee
    if len(surse) != len(idee.planuri):
        raise EroareMontaj(f"{len(surse)} surse pentru {len(idee.planuri)} planuri.")
    # la un film legat, fiecare cadru se folosește întreg, de la primul frame (startul lui = finalul precedentului)
    momente = [0.0] * len(idee.cadre) if salvata.regie.inlantuit else momente_in_plan(idee.cadre, miscari_surse(surse))
    cadre = [
        CadruMontaj(imagine=surse[c.plan - 1], de_la=c.de_la, pana_la=c.pana_la, inceput_sursa=moment)
        for c, moment in zip(idee.cadre, momente, strict=True)
    ]
    if cadre and 0 < salvata.durata - cadre[-1].pana_la <= PRAG_NEGRU:
        cadre[-1] = cadre[-1].model_copy(update={"pana_la": float(salvata.durata)})
    return cadre


def placeholdere_pentru(salvata: IdeeSalvata, folder: Path) -> list[Path]:
    """Câte o imagine de test pentru fiecare plan (fără generare)."""
    folder.mkdir(parents=True, exist_ok=True)
    font = preset_pentru(salvata.format).text.font
    return [
        genereaza_placeholder(i, plan.descriere, font, folder / f"plan_{i:02d}.png")
        for i, plan in enumerate(salvata.idee.planuri, start=1)
    ]


def pozitii_text_automat(salvata: IdeeSalvata, surse: list[Path], folder: Path, preferata: float | None = None) -> dict[int, float]:
    """Controlul „textul nu acoperă fețe”: montează clipul fără text, găsește fețele și alege poziția fiecărui text."""
    from app.services.text_fete import (
        pozitii_fara_fete,  # import local: text_fete importă controlul de calitate
    )

    fara_text = salvata.model_copy(update={
        "idee": salvata.idee.model_copy(update={"text_ecran": []}),
        "regie": salvata.regie.model_copy(update={"pozitii_text": {}}),
    })
    video = monteaza_idee(fara_text, surse, folder / "fara_text.mp4")
    return pozitii_fara_fete(video, salvata.idee.text_ecran, preset_pentru(salvata.format).text, folder / "control_text",
                             preferata)


def monteaza_idee(salvata: IdeeSalvata, surse: list[Path], iesire: Path, ambianta: list[PistaAmbianta] = ()) -> Path:
    return monteaza(
        ambianta=list(ambianta),
        zoom=salvata.regie.zoom,
        pozitii=salvata.regie.pozitii_text,
        cadre=cadre_din_idee(salvata, surse),
        texte=salvata.idee.text_ecran,
        audio=stocare.cale_audio(salvata.piesa_id),
        start_audio=salvata.fragment.start,
        durata=float(salvata.durata),
        preset=preset_pentru(salvata.format),
        iesire=iesire,
    )
