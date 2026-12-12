"""Textul de pe ecran nu acoperă fețele (controlul de calitate al rețetei ugc).

Din clipul montat fără text se extrag câteva cadre din intervalul fiecărui text; Claude marchează unde sunt fețele
(marginea de sus și de jos, pe verticală). Dacă poziția textului acoperă o față, textul se mută automat în prima
zonă liberă: sus (sub taburile TikTok), jos-mijloc sau mijloc, niciodată în ultimele 20% (interfața TikTok).
"""

import logging
import subprocess
import tempfile
from pathlib import Path

from app.models.baza import SchemaStricta
from app.models.idei import TextEcran
from app.models.montaj import StilText
from app.services.claude import EroareClaude, cere_structurat
from app.services.control_calitate import optiuni_control
from app.services.grafica import INALTIME, randeaza_text

log = logging.getLogger(__name__)

ZONE = (0.24, 0.68, 0.5)  # centrul textului: sus, jos-mijloc, mijloc
LIMITA_SUS, LIMITA_JOS = 0.10, 0.80  # deasupra: taburile; dedesubt: descrierea și butoanele TikTok
MARGINE = 0.02  # spațiu liber între text și o față
MOMENTE_PE_TEXT = 4


class Fata(SchemaStricta):
    sus: float  # creștetul sau fruntea, fracție din înălțime (0 = sus)
    jos: float  # bărbia


class CadruFete(SchemaStricta):
    cadru: int
    fete: list[Fata]


class FeteInCadre(SchemaStricta):
    cadre: list[CadruFete]


SISTEM_FETE = """Ești controlul de calitate pentru textul de pe ecran al unui clip vertical 9:16.
Primești câteva cadre (imagini). Deschide FIECARE imagine cu Read. Pentru fiecare față de om vizibilă (și parțial,
și din profil, și acoperită de mâini), dă marginea de sus (creștetul capului) și de jos (bărbia), ca fracții din
înălțimea imaginii: 0 = marginea de sus, 1 = marginea de jos. Fără nicio față: listă goală. Nu inventa fețe.
Întoarce câte un element în `cadre` pentru fiecare cadru, cu numărul lui."""


def inaltime_text(text: str, stil: StilText) -> float:
    """Cât din înălțimea cadrului ocupă textul randat (fracție)."""
    with tempfile.TemporaryDirectory() as tmp:
        from PIL import Image

        with Image.open(randeaza_text(text, stil, Path(tmp) / "t.png")) as imagine:
            return imagine.height / INALTIME


def suprapunere(centru: float, inaltime: float, fete: list[tuple[float, float]]) -> float:
    """Cât se suprapune banda textului (cu margine) peste fețe, în fracții de înălțime."""
    a, b = centru - inaltime / 2 - MARGINE, centru + inaltime / 2 + MARGINE
    return sum(max(0.0, min(b, jos) - max(a, sus)) for sus, jos in fete)


def in_zona_sigura(centru: float, inaltime: float) -> bool:
    return centru - inaltime / 2 >= LIMITA_SUS and centru + inaltime / 2 <= LIMITA_JOS


def alege_pozitie(inaltime: float, fete: list[tuple[float, float]], preferata: float) -> float:
    """Poziția preferată dacă e liberă; altfel prima zonă liberă și sigură; altfel zona cea mai puțin acoperită."""
    if suprapunere(preferata, inaltime, fete) == 0 and in_zona_sigura(preferata, inaltime):
        return preferata
    sigure = [z for z in ZONE if in_zona_sigura(z, inaltime)] or list(ZONE)
    libere = [z for z in sigure if suprapunere(z, inaltime, fete) == 0]
    return libere[0] if libere else min(sigure, key=lambda z: suprapunere(z, inaltime, fete))


def momente_text(text: TextEcran) -> list[float]:
    a, b = text.de_la + 0.2, max(text.pana_la - 0.2, text.de_la + 0.2)
    return [round(a + (b - a) * i / (MOMENTE_PE_TEXT - 1), 2) for i in range(MOMENTE_PE_TEXT)]


def fete_in_cadre(video: Path, momente: list[float], folder: Path) -> dict[int, list[tuple[float, float]]]:
    """Cadrul i (de la `momente[i]`) → fețele din el, ca benzi verticale (sus, jos).

    Căile sunt absolute: `claude -p` rulează în alt folder și altfel nu găsește cadrele."""
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    linii = []
    for i, moment in enumerate(momente):
        cale = folder / f"fete_{i:02d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{moment:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=540:960", str(cale)], check=True)
        linii.append(f"Cadrul {i}: {cale}")
    raspuns = cere_structurat(SISTEM_FETE, "\n".join(linii), FeteInCadre, optiuni_control(folder))
    if len(raspuns.cadre) < len(momente):  # un control care n-a citit cadrele nu e un „nicio față”
        raise EroareClaude(f"Controlul fețelor a întors {len(raspuns.cadre)} cadre din {len(momente)}.")
    return {c.cadru: [(f.sus, f.jos) for f in c.fete] for c in raspuns.cadre}


def pozitii_fara_fete(video_fara_text: Path, texte: list[TextEcran], stil: StilText, folder: Path,
                      preferata: float | None = None) -> dict[int, float]:
    """Textul j → poziția (centrul pe verticală) la care nu acoperă nicio față în intervalul lui."""
    preferata = preferata or stil.pozitie_y
    momente, al_cui = [], []
    for j, text in enumerate(texte):
        for moment in momente_text(text):
            momente.append(moment)
            al_cui.append(j)
    fete = fete_in_cadre(video_fara_text, momente, folder)
    pozitii = {}
    for j, text in enumerate(texte):
        fete_text = [f for i, cine in enumerate(al_cui) if cine == j for f in fete.get(i, [])]
        pozitii[j] = alege_pozitie(inaltime_text(text.text, stil), fete_text, preferata)
        if pozitii[j] != preferata:
            log.info("Textul „%s” acoperea o față: îl mut la %.2f din înălțime.", text.text, pozitii[j])
    return pozitii
