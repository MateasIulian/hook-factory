"""Stocarea în foldere: piese/<piesa_id>/{piesa.mp3, versuri.txt, analiza.json, idei/<idee_id>.json}."""

import json
import logging
import secrets
import shutil
from pathlib import Path

from app.config import setari
from app.models.idei import IdeeSalvata
from app.models.piesa import AnalizaAudio, Vers

log = logging.getLogger(__name__)

FISIER_AUDIO = "piesa.mp3"
FISIER_VERSURI = "versuri.txt"
FISIER_ANALIZA = "analiza.json"
FISIER_TITLU = "titlu.txt"
FISIER_VERSURI_TIMP = "versuri_timp.json"
FISIER_START_ALES = "start_fragment.txt"
DIR_IDEI = "idei"


class PiesaInexistenta(Exception):
    """Nu există piesă cu acest ID."""


class IdeeInexistenta(Exception):
    """Nu există idee cu acest ID."""


def genereaza_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def dir_piesa(piesa_id: str) -> Path:
    return setari().dir_piese / piesa_id


def creeaza_piesa(continut_mp3: bytes, versuri: str, titlu: str = "") -> str:
    """Creează folderul piesei, salvează mp3-ul, versurile și titlul; întoarce ID-ul."""
    piesa_id = genereaza_id("p")
    folder = dir_piesa(piesa_id)
    folder.mkdir(parents=True)
    (folder / FISIER_AUDIO).write_bytes(continut_mp3)
    (folder / FISIER_VERSURI).write_text(versuri, encoding="utf-8")
    (folder / FISIER_TITLU).write_text(titlu, encoding="utf-8")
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


def salveaza_versuri(piesa_id: str, versuri: str) -> None:
    (dir_piesa(piesa_id) / FISIER_VERSURI).write_text(versuri.strip(), encoding="utf-8")


def salveaza_versuri_timp(piesa_id: str, versuri: list[Vers]) -> None:
    continut = json.dumps([v.model_dump() for v in versuri], ensure_ascii=False, indent=1)
    (dir_piesa(piesa_id) / FISIER_VERSURI_TIMP).write_text(continut, encoding="utf-8")


def citeste_versuri_timp(piesa_id: str) -> list[Vers]:
    """Versurile cu timpi: textul corectat de om, cu timpii lui Whisper.

    Același număr de rânduri: rând cu rând. Altfel: potrivire pe cuvinte (aliniere_versuri),
    ca textul corectat să păstreze timpii chiar dacă rândurile au fost unite sau despărțite."""
    from app.services.aliniere_versuri import (
        aliniaza_versuri,  # import local: aliniere_versuri e un serviciu
    )

    cale = dir_piesa(piesa_id) / FISIER_VERSURI_TIMP
    if not cale.is_file():
        return []
    versuri = [Vers.model_validate(v) for v in json.loads(cale.read_text("utf-8"))]
    text = citeste_versuri(piesa_id)
    corectate = [r.strip() for r in text.splitlines() if r.strip()]
    if len(corectate) == len(versuri):
        return [v.model_copy(update={"text": rand}) for v, rand in zip(versuri, corectate, strict=True)]
    return aliniaza_versuri(text, versuri)


def salveaza_start_ales(piesa_id: str, start: float | None) -> None:
    """Startul fragmentului ales de om (secunde în piesă); None îl șterge (revine alegerea automată)."""
    cale = dir_piesa(piesa_id) / FISIER_START_ALES
    if start is None:
        cale.unlink(missing_ok=True)
    else:
        cale.write_text(f"{start}", encoding="utf-8")


def citeste_start_ales(piesa_id: str) -> float | None:
    cale = dir_piesa(piesa_id) / FISIER_START_ALES
    return float(cale.read_text("utf-8")) if cale.is_file() else None


def salveaza_titlu(piesa_id: str, titlu: str) -> None:
    (dir_piesa(piesa_id) / FISIER_TITLU).write_text(titlu.strip(), encoding="utf-8")


FISIER_ARTIST = "artist.txt"


def salveaza_artist(piesa_id: str, artist: str) -> None:
    (dir_piesa(piesa_id) / FISIER_ARTIST).write_text(artist.strip(), encoding="utf-8")


def citeste_artist(piesa_id: str) -> str:
    """Artistul piesei (ex. „Killa Fonic feat. Carla's Dreams”); gol dacă nu e cunoscut."""
    cale = dir_piesa(piesa_id) / FISIER_ARTIST
    return cale.read_text("utf-8").strip() if cale.is_file() else ""


def titlu_cu_artist(piesa_id: str) -> str:
    """„Artist – Titlu” (titlul de final al clipurilor ugc); doar titlul, dacă artistul nu e cunoscut."""
    titlu, artist = citeste_titlu(piesa_id), citeste_artist(piesa_id)
    return f"{artist} – {titlu}" if artist and titlu else titlu


FISIER_CUVINTE_TIMP = "cuvinte_timp.json"


def salveaza_cuvinte_timp(piesa_id: str, cuvinte: list) -> None:
    """Cuvintele transcrise, cu timpii și încrederea lor (Whisper)."""
    date = [c.model_dump() for c in cuvinte]
    (dir_piesa(piesa_id) / FISIER_CUVINTE_TIMP).write_text(json.dumps(date, ensure_ascii=False, indent=1), encoding="utf-8")


def citeste_titlu(piesa_id: str) -> str:
    """Titlul piesei; gol pentru piesele încărcate fără titlu."""
    cale = dir_piesa(piesa_id) / FISIER_TITLU
    return cale.read_text("utf-8").strip() if cale.is_file() else ""


def sterge_piesa(piesa_id: str) -> None:
    shutil.rmtree(dir_piesa(piesa_id))
    log.info("Piesă ștearsă: %s", piesa_id)


def salveaza_idee(idee: IdeeSalvata) -> None:
    folder = dir_piesa(idee.piesa_id) / DIR_IDEI
    folder.mkdir(exist_ok=True)
    (folder / f"{idee.idee.idee_id}.json").write_text(idee.model_dump_json(), encoding="utf-8")


def salveaza_personaj(piesa_id: str, idee_id: str, identificator: str, imagine: Path, tip: str = "personaj") -> None:
    """Personajul generat al unei idei (sau foaia lui, `tip="sheet"`), refolosit la reîncercări
    (același om, fără credite în plus)."""
    folder = dir_piesa(piesa_id) / DIR_IDEI
    shutil.copyfile(imagine, folder / f"{idee_id}_{tip}{imagine.suffix}")
    (folder / f"{idee_id}_{tip}.txt").write_text(identificator, encoding="utf-8")


def citeste_personaj(piesa_id: str, idee_id: str, tip: str = "personaj") -> tuple[str, Path] | None:
    folder = dir_piesa(piesa_id) / DIR_IDEI
    identificator = folder / f"{idee_id}_{tip}.txt"
    imagini = [f for f in folder.glob(f"{idee_id}_{tip}.*") if f.suffix != ".txt"]
    if not (identificator.is_file() and imagini):
        return None
    return identificator.read_text("utf-8").strip(), imagini[0]


def citeste_idee(idee_id: str) -> IdeeSalvata:
    gasite = list(setari().dir_piese.glob(f"*/{DIR_IDEI}/{idee_id}.json"))
    if not gasite:
        raise IdeeInexistenta(idee_id)
    return IdeeSalvata.model_validate_json(gasite[0].read_text("utf-8"))


def _fisier_existent(piesa_id: str, nume: str) -> Path:
    cale = dir_piesa(piesa_id) / nume
    if not cale.is_file():
        raise PiesaInexistenta(piesa_id)
    return cale
