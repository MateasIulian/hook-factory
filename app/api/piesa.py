"""Ruta POST /piesa: încarcă piesa și versurile, apoi analizează audio."""

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import setari
from app.models.piesa import PiesaRaspuns
from app.services import stocare
from app.services.audio import EroareAudio, analizeaza_piesa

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
    versuri: Annotated[str, Form()],
    titlu: Annotated[str, Form()] = "",
) -> PiesaRaspuns:
    continut = fisier.file.read()
    valideaza_fisier(fisier, continut)
    if not versuri.strip():
        raise HTTPException(400, "Versurile nu pot fi goale.")

    titlu = titlu.strip() or Path(fisier.filename or "").stem
    piesa_id = stocare.creeaza_piesa(continut, versuri.strip(), titlu)
    try:
        analiza = analizeaza_piesa(stocare.cale_audio(piesa_id))
    except EroareAudio as exc:
        stocare.sterge_piesa(piesa_id)
        log.warning("Piesă respinsă (%s): %s", fisier.filename, exc)
        raise HTTPException(400, "Fișierul nu poate fi citit ca mp3.") from exc

    stocare.salveaza_analiza(piesa_id, analiza)
    return PiesaRaspuns(piesa_id=piesa_id, titlu=titlu, durata_piesa=analiza.durata, bpm=analiza.bpm)
