"""Transcrierea automată a versurilor cu Whisper (faster-whisper, local, fără API)."""

import logging
import time
from functools import lru_cache
from pathlib import Path

import librosa
from faster_whisper import WhisperModel

from app.config import setari

log = logging.getLogger(__name__)

RATA_WHISPER = 16000  # Whisper lucrează pe mono la 16 kHz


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


def transcrie(cale: Path) -> str:
    """Versurile piesei, câte un rând pe segment cântat, gata de corectat de om.

    Rulează ambele moduri și păstrează varianta cu mai multe cuvinte distincte
    (repetițiile inventate de Whisper nu cresc numărul de cuvinte distincte)."""
    inceput = time.time()
    # Decodăm noi audio-ul (librosa): decodorul PyAV din faster-whisper nu merge cu versiunea instalată.
    semnal, _ = librosa.load(cale, sr=RATA_WHISPER, mono=True)
    variante = {nume: _transcrie_mod(semnal, optiuni) for nume, optiuni in MODURI.items()}
    ales = max(variante, key=lambda nume: cuvinte_distincte(variante[nume]))
    randuri = variante[ales]
    if not randuri:
        raise EroareTranscriere(f"Nu am găsit versuri în {cale.name}.")
    log.info(
        "Transcris %s: %d rânduri, mod %s (%s), %.0f s",
        cale.name, len(randuri), ales,
        ", ".join(f"{n}: {cuvinte_distincte(v)} cuvinte distincte" for n, v in variante.items()),
        time.time() - inceput,
    )
    return "\n".join(randuri)


def _transcrie_mod(semnal, optiuni: dict) -> list[str]:
    segmente, _ = model_whisper().transcribe(
        semnal,
        language=setari().limba_versuri,  # None = detectare automată
        condition_on_previous_text=False,  # evită buclele de text repetat, frecvente la muzică
        beam_size=5,
        **optiuni,
    )
    return [s.text.strip() for s in segmente if s.text.strip()]


def cuvinte_distincte(randuri: list[str]) -> int:
    return len({cuvant.strip(".,!?;:\"'„”").casefold() for rand in randuri for cuvant in rand.split()})
