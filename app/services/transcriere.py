"""Transcrierea automată a versurilor cu Whisper (faster-whisper, local, fără API)."""

import logging
import time
from functools import lru_cache
from pathlib import Path

import librosa
import numpy as np
from faster_whisper import WhisperModel

from app.config import setari
from app.models.piesa import Cuvant, Vers

log = logging.getLogger(__name__)

RATA_WHISPER = 16000  # Whisper lucrează pe mono la 16 kHz
PAUZA_VERS = 0.8  # secunde de pauză între cuvinte care despart două versuri
PRAG_LINISTE = 0.15  # sub atât din nivelul mediu al piesei, porțiunea e considerată liniște


class EroareTranscriere(Exception):
    """Whisper nu a găsit versuri în piesă."""


@lru_cache(maxsize=1)
def model_whisper() -> WhisperModel:
    """Modelul se încarcă o singură dată (prima dată se și descarcă, ~1,6 GB)."""
    s = setari()
    log.info("Încarc Whisper %s", s.model_whisper)
    return WhisperModel(s.model_whisper, device="cpu", compute_type="int8")


# Două moduri, pentru că niciunul nu câștigă la toate piesele (testat 12.12 pe 4 piese):
# fără VAD prinde vocea peste instrumente, dar poate sări o strofă după un intro lung;
# VAD cu prag mic păstrează strofele, dar uneori pierde vocea acoperită de instrumente.
MODURI: dict[str, dict] = {
    "fara_vad": {"vad_filter": False},
    "vad_prag_mic": {
        "vad_filter": True,
        "vad_parameters": {"threshold": 0.15, "min_silence_duration_ms": 1500, "speech_pad_ms": 600},
    },
}


def transcrie(cale: Path) -> list[Vers]:
    """Versurile piesei cu timpii lor, câte un vers pe segment cântat, gata de corectat de om."""
    return transcrie_cu_cuvinte(cale)[0]


def transcrie_cu_cuvinte(cale: Path) -> tuple[list[Vers], list[Cuvant]]:
    """Versurile piesei și cuvintele lor, fiecare cu timpii și încrederea Whisper.

    Rulează ambele moduri și păstrează varianta cu mai multe cuvinte distincte
    (repetițiile inventate de Whisper nu cresc numărul de cuvinte distincte)."""
    inceput = time.time()
    # Decodăm noi audio-ul (librosa): decodorul PyAV din faster-whisper nu merge cu versiunea instalată.
    semnal, _ = librosa.load(cale, sr=RATA_WHISPER, mono=True)
    variante = {}
    for nume, optiuni in MODURI.items():
        versuri, cuvinte = _transcrie_mod(semnal, optiuni)
        versuri = fara_liniste(versuri, semnal)
        variante[nume] = (versuri, cuvinte_din_versuri(cuvinte, versuri))
    ales = max(variante, key=lambda nume: cuvinte_distincte([v.text for v in variante[nume][0]]))
    versuri, cuvinte = variante[ales]
    if not versuri:
        raise EroareTranscriere(f"Nu am găsit versuri în {cale.name}.")
    log.info(
        "Transcris %s: %d versuri, %d cuvinte, mod %s (%s), %.0f s",
        cale.name, len(versuri), len(cuvinte), ales,
        ", ".join(f"{n}: {cuvinte_distincte([x.text for x in v[0]])} cuvinte distincte" for n, v in variante.items()),
        time.time() - inceput,
    )
    return versuri, cuvinte


def cuvinte_din_versuri(cuvinte: list[Cuvant], versuri: list[Vers]) -> list[Cuvant]:
    """Doar cuvintele care țin de versurile păstrate (cele „auzite” în liniște dispar și ele)."""
    return [c for c in cuvinte if any(v.de_la <= c.de_la and c.pana_la <= v.pana_la for v in versuri)]


def text_versuri(versuri: list[Vers]) -> str:
    return "\n".join(v.text for v in versuri)


def _transcrie_mod(semnal, optiuni: dict) -> tuple[list[Vers], list[Cuvant]]:
    segmente, _ = model_whisper().transcribe(
        semnal,
        language=setari().limba_versuri,  # None = detectare automată
        condition_on_previous_text=False,  # evită buclele de text repetat, frecvente la muzică
        beam_size=5,
        word_timestamps=True,  # timpii versurilor se rafinează pe cuvinte
        **optiuni,
    )
    versuri, cuvinte = [], []
    for s in segmente:
        versuri += versuri_din_cuvinte(s.words or [])
        cuvinte += [Cuvant(text=c.word.strip(), de_la=round(c.start, 2), pana_la=round(c.end, 2),
                           probabilitate=round(c.probability, 3)) for c in s.words or [] if c.word.strip()]
    return versuri, cuvinte


def versuri_din_cuvinte(cuvinte: list) -> list[Vers]:
    """Versurile unui segment, cu timpii exacți ai cuvintelor (început = primul cuvânt, final = ultimul).

    Segmentul se rupe unde între două cuvinte e o pauză mai lungă de PAUZA_VERS: Whisper întinde
    altfel finalul segmentului peste partea instrumentală."""
    grupuri: list[list] = []
    for cuvant in cuvinte:
        if grupuri and cuvant.start - grupuri[-1][-1].end <= PAUZA_VERS:
            grupuri[-1].append(cuvant)
        else:
            grupuri.append([cuvant])
    versuri = []
    for grup in grupuri:
        text = "".join(c.word for c in grup).strip()
        if text:
            versuri.append(Vers(de_la=round(grup[0].start, 2), pana_la=round(grup[-1].end, 2), text=text))
    return versuri


def fara_liniste(versuri: list[Vers], semnal) -> list[Vers]:
    """Scoate versurile „auzite” în liniște: pe porțiuni aproape mute, Whisper inventează text
    (ex. „Să vă mulțumim pentru vizionare”, la finalul unui videoclip)."""
    referinta = float(np.sqrt(np.mean(semnal**2))) or 1.0
    pastrate = []
    for v in versuri:
        bucata = semnal[int(v.de_la * RATA_WHISPER) : int(v.pana_la * RATA_WHISPER)]
        nivel = float(np.sqrt(np.mean(bucata**2))) if bucata.size else 0.0
        if nivel >= PRAG_LINISTE * referinta:
            pastrate.append(v)
        else:
            log.info("Vers eliminat (liniște, %.0f%% din nivelul piesei): %s", 100 * nivel / referinta, v.text)
    return pastrate


def cuvinte_distincte(randuri: list[str]) -> int:
    return len({cuvant.strip(".,!?;:\"'„”").casefold() for rand in randuri for cuvant in rand.split()})
