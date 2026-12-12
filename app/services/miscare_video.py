"""Cât se mișcă imaginea într-un video generat: din fiecare plan tăiem momentele cu mișcare."""

import logging
import subprocess
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

PAS = 0.1  # secunde între cadrele analizate
LATIME, INALTIME = 72, 128  # cadrele se micșorează mult: contează doar cât se schimbă imaginea


class EroareMiscare(Exception):
    """FFmpeg nu a putut citi video-ul."""


def miscare(cale: Path) -> list[float]:
    """Schimbarea medie a imaginii (0–1) la fiecare PAS secunde: elementul i e diferența dintre
    cadrul de la i·PAS și cel de la (i+1)·PAS. Lungimea listei × PAS ≈ durata video-ului."""
    proces = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(cale), "-vf", f"fps={1 / PAS:g},scale={LATIME}:{INALTIME},format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True,
    )
    if proces.returncode != 0 or not proces.stdout:
        raise EroareMiscare(f"Nu pot citi {cale.name}: {proces.stderr.decode(errors='replace')[-200:]}")
    cadre = np.frombuffer(proces.stdout, np.uint8).reshape(-1, INALTIME, LATIME).astype(np.float32)
    return [float(x) for x in np.abs(np.diff(cadre, axis=0)).mean(axis=(1, 2)) / 255]


def ferestre_cu_miscare(miscari: list[float], lungimi: list[float], pas: float = PAS) -> list[float] | None:
    """Începuturile ferestrelor de `lungimi` secunde, în ordine și fără suprapunere (același moment
    nu apare de două ori), cu cea mai multă mișcare în total. None dacă nu încap în video."""
    n = len(miscari)
    pasi = [max(1, round(lungime / pas)) for lungime in lungimi]
    if not pasi or sum(pasi) > n:
        return None
    prefix = np.concatenate([[0.0], np.cumsum(miscari)])
    m = len(pasi)
    # cel_mai_bun[i][e]: mișcarea maximă a primelor i ferestre, toate terminate până la pasul e
    cel_mai_bun = np.full((m + 1, n + 1), -np.inf)
    cel_mai_bun[0, :] = 0.0
    luata = np.zeros((m + 1, n + 1), dtype=bool)  # fereastra i se termină exact la pasul e
    for i in range(1, m + 1):
        p = pasi[i - 1]
        for e in range(1, n + 1):
            cel_mai_bun[i, e] = cel_mai_bun[i, e - 1]
            if e >= p and cel_mai_bun[i - 1, e - p] > -np.inf:
                candidat = cel_mai_bun[i - 1, e - p] + prefix[e] - prefix[e - p]
                if candidat > cel_mai_bun[i, e]:
                    cel_mai_bun[i, e], luata[i, e] = candidat, True
    starturi = [0.0] * m
    e = n
    for i in range(m, 0, -1):
        while not luata[i, e]:
            e -= 1
        e -= pasi[i - 1]
        starturi[i - 1] = round(e * pas, 3)
    return starturi


def durata_video(cale: Path) -> float:
    """Durata unui video, în secunde (ffprobe)."""
    proces = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(cale)],
        capture_output=True, text=True,
    )
    try:
        return float(proces.stdout.strip())
    except ValueError as exc:
        raise EroareMiscare(f"Nu pot citi durata lui {cale.name}") from exc
