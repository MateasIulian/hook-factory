"""Ruta POST /piesa: încarcă piesa (și versurile, sau le transcrie), apoi analizează audio."""

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import setari
from app.models.piesa import PiesaRaspuns
from app.services.piese import PiesaInvalida, adauga_piesa

log = logging.getLogger(__name__)

router = APIRouter()


def valideaza_fisier(fisier: UploadFile, continut: bytes) -> None:
    if not (fisier.filename or "").lower().endswith(".mp3"):
        raise HTTPException(400, "Fișierul trebuie să fie mp3.")
    if not continut:
        raise HTTPException(400, "Fișierul e gol.")
    max_octeti = setari().max_mb_piesa * 1024 * 1024
    if len(continut) > max_octeti:
        raise HTTPException(400, f"Fișierul depășește {setari().max_mb_piesa} MB.")


@router.post("/piesa", response_model=PiesaRaspuns)
def incarca_piesa(
    fisier: Annotated[UploadFile, File()],
    versuri: Annotated[str, Form()] = "",  # opțional: lipsă sau gol = transcriere automată (Whisper)
    titlu: Annotated[str, Form()] = "",
) -> PiesaRaspuns:
    continut = fisier.file.read()
    valideaza_fisier(fisier, continut)
    titlu = titlu.strip() or Path(fisier.filename or "").stem
    try:
        piesa_id, analiza = adauga_piesa(continut, versuri, titlu)
    except PiesaInvalida as exc:
        log.warning("Piesă respinsă (%s): %s", fisier.filename, exc)
        raise HTTPException(400, f"Piesa nu poate fi folosită: {exc}") from exc
    return PiesaRaspuns(piesa_id=piesa_id, titlu=titlu, durata_piesa=analiza.durata, bpm=analiza.bpm)
