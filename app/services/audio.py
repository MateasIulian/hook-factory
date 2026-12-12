"""Analiza audio: durata, tempo, beat-uri și energia pe ferestre."""

import logging
from pathlib import Path

import librosa
import numpy as np

from app.models.piesa import AnalizaAudio

log = logging.getLogger(__name__)

RATA_ESANTIONARE = 22050
PAS_ENERGIE = 0.5  # secunde


class EroareAudio(Exception):
    """Fișierul nu poate fi decodat ca audio."""


def incarca_audio(cale: Path) -> np.ndarray:
    try:
        semnal, _ = librosa.load(cale, sr=RATA_ESANTIONARE, mono=True)
    except Exception as exc:
        raise EroareAudio(f"Nu pot decoda fișierul audio: {exc}") from exc
    if semnal.size == 0:
        raise EroareAudio("Fișierul audio e gol.")
    return semnal


def detecteaza_beaturi(semnal: np.ndarray) -> tuple[float, list[float]]:
    # trim=False: păstrăm și beat-urile din părțile încete (intro, strofe).
    tempo, cadre = librosa.beat.beat_track(y=semnal, sr=RATA_ESANTIONARE, trim=False)
    bpm = float(np.atleast_1d(tempo)[0])
    timpi = librosa.frames_to_time(cadre, sr=RATA_ESANTIONARE)
    return round(bpm, 1), [round(float(t), 3) for t in timpi]


def calculeaza_energie(semnal: np.ndarray, pas: float = PAS_ENERGIE) -> list[float]:
    """Energia RMS pe ferestre de `pas` secunde, normalizată la 0–1."""
    lungime = int(pas * RATA_ESANTIONARE)
    rms = librosa.feature.rms(y=semnal, frame_length=lungime, hop_length=lungime, center=False)[0]
    maxim = float(rms.max()) if rms.size else 0.0
    if maxim > 0:
        rms = rms / maxim
    return [round(float(v), 4) for v in rms]


def analizeaza_piesa(cale: Path) -> AnalizaAudio:
    log.info("Analizez %s", cale.name)
    semnal = incarca_audio(cale)
    bpm, beaturi = detecteaza_beaturi(semnal)
    analiza = AnalizaAudio(
        durata=round(semnal.size / RATA_ESANTIONARE, 2),
        bpm=bpm,
        beaturi=beaturi,
        pas_energie=PAS_ENERGIE,
        energie=calculeaza_energie(semnal),
    )
    log.info("Analiză gata: %.1f s, %.1f BPM, %d beat-uri", analiza.durata, bpm, len(beaturi))
    return analiza
