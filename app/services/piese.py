"""Adăugarea unei piese: salvare, analiză audio și, dacă lipsesc versurile, transcriere cu Whisper."""

import logging

from app.models.piesa import AnalizaAudio
from app.services import stocare
from app.services.audio import EroareAudio, analizeaza_piesa
from app.services.transcriere import EroareTranscriere, text_versuri, transcrie

log = logging.getLogger(__name__)


class PiesaInvalida(Exception):
    """Fișierul nu e audio sau nu are versuri (nici date, nici găsite de Whisper)."""


def adauga_piesa(continut_mp3: bytes, versuri: str, titlu: str) -> tuple[str, AnalizaAudio]:
    """Creează piesa și o analizează; versurile goale se transcriu automat. Întoarce (piesa_id, analiza).

    La orice eroare, piesa parțială se șterge, ca să nu rămână resturi pe disc."""
    piesa_id = stocare.creeaza_piesa(continut_mp3, versuri.strip(), titlu)
    try:
        analiza = analizeaza_piesa(stocare.cale_audio(piesa_id))
        if not versuri.strip():
            transcrise = transcrie(stocare.cale_audio(piesa_id))
            stocare.salveaza_versuri(piesa_id, text_versuri(transcrise))
            stocare.salveaza_versuri_timp(piesa_id, transcrise)
    except (EroareAudio, EroareTranscriere) as exc:
        stocare.sterge_piesa(piesa_id)
        raise PiesaInvalida(str(exc)) from exc
    stocare.salveaza_analiza(piesa_id, analiza)
    return piesa_id, analiza
