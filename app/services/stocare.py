"""Stocarea pieselor în foldere: piese/<piesa_id>/{piesa.mp3, versuri.txt, analiza.json}."""

import logging
import secrets
from pathlib import Path

from app.config import setari
from app.models.piesa import AnalizaAudio

log = logging.getLogger(__name__)

FISIER_AUDIO = "piesa.mp3"
FISIER_VERSURI = "versuri.txt"
FISIER_ANALIZA = "analiza.json"


class PiesaInexistenta(Exception):
    """Nu există piesă cu acest ID."""


def genereaza_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def dir_piesa(piesa_id: str) -> Path:
    return setari().dir_piese / piesa_id


def creeaza_piesa(continut_mp3: bytes, versuri: str) -> str:
    """Creează folderul piesei, salvează mp3-ul și versurile; întoarce ID-ul."""
    piesa_id = genereaza_id("p")
    folder = dir_piesa(piesa_id)
    folder.mkdir(parents=True)
    (folder / FISIER_AUDIO).write_bytes(continut_mp3)
    (folder / FISIER_VERSURI).write_text(versuri, encoding="utf-8")
    log.info("Piesă salvată: %s", piesa_id)
    return piesa_id


def cale_audio(piesa_id: str) -> Path:
    return _fisier_existent(piesa_id, FISIER_AUDIO)


def salveaza_analiza(piesa_id: str, analiza: AnalizaAudio) -> None:
    (dir_piesa(piesa_id) / FISIER_ANALIZA).write_text(analiza.model_dump_json(), encoding="utf-8")


def citeste_analiza(piesa_id: str) -> AnalizaAudio:
    return AnalizaAudio.model_validate_json(_fisier_existent(piesa_id, FISIER_ANALIZA).read_text("utf-8"))


def citeste_versuri(piesa_id: str) -> str:
    return _fisier_existent(piesa_id, FISIER_VERSURI).read_text("utf-8")


def sterge_piesa(piesa_id: str) -> None:
    folder = dir_piesa(piesa_id)
    for fisier in folder.glob("*"):
        fisier.unlink()
    folder.rmdir()
    log.info("Piesă ștearsă: %s", piesa_id)


def _fisier_existent(piesa_id: str, nume: str) -> Path:
    cale = dir_piesa(piesa_id) / nume
    if not cale.is_file():
        raise PiesaInexistenta(piesa_id)
    return cale
