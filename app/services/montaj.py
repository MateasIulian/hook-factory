"""Montajul FFmpeg: imagini cu mișcare de cameră, tranziții pe beat, grading, text, „AI”, audio.

Timpii tranzițiilor: fiecare tranziție e centrată pe granița dintre cadre (deci pe beat).
Cu tranziția T, cadrul k are lungimea:
  primul  = b1 + T/2,   din mijloc = (b[k+1] - b[k]) + T,   ultimul = (D - b[n-1]) + T/2,
iar xfade-ul k pornește la b[k] - T/2. Totalul iese exact D.
"""

import logging
import subprocess
import tempfile
from pathlib import Path

from app.models.idei import TextEcran
from app.models.montaj import CadruMontaj, Miscare, Preset
from app.services.grafica import INALTIME, LATIME, randeaza_eticheta_ai, randeaza_text

log = logging.getLogger(__name__)

FPS = 30
SCALARE = 2  # imaginile se măresc de 2× înainte de zoompan, ca mișcarea să fie lină
POZITIE_ETICHETA = (40, 140)  # colțul stânga-sus, sub bara de taburi TikTok


class EroareMontaj(Exception):
    """FFmpeg a eșuat sau datele de montaj sunt invalide."""


def lungimi_segmente(cadre: list[CadruMontaj], tranzitie: float) -> list[float]:
    """Cât durează fiecare segment video, ca tranzițiile să fie centrate pe granițe."""
    if len(cadre) == 1:
        return [cadre[0].pana_la - cadre[0].de_la]
    lungimi = []
    for i, cadru in enumerate(cadre):
        extra = tranzitie / 2 if i in (0, len(cadre) - 1) else tranzitie
        lungimi.append(cadru.pana_la - cadru.de_la + extra)
    return lungimi


def filtru_miscare(miscare: Miscare, intensitate: float, cadre_video: int) -> str:
    """Ken Burns cu zoompan pe imaginea mărită; `on` = numărul cadrului video curent."""
    progres = f"(on/{max(cadre_video - 1, 1)})"
    zoom_pan = 1 + intensitate
    zoom = {
        "zoom_in": f"1+{intensitate}*{progres}",
        "zoom_out": f"{1 + intensitate}-{intensitate}*{progres}",
    }.get(miscare, f"{zoom_pan}")
    centru_x, centru_y = "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    x = {
        "pan_stanga": f"(iw-iw/zoom)*(1-{progres})",
        "pan_dreapta": f"(iw-iw/zoom)*{progres}",
    }.get(miscare, centru_x)
    y = {"pan_sus": f"(ih-ih/zoom)*(1-{progres})"}.get(miscare, centru_y)
    return (
        f"scale={LATIME * SCALARE}:{INALTIME * SCALARE},"
        f"zoompan=z='{zoom}':x='{x}':y='{y}':d={cadre_video}:s={LATIME}x{INALTIME}:fps={FPS},"
        f"setsar=1,format=yuv420p"
    )


def construieste_filtru(
    cadre: list[CadruMontaj],
    texte: list[TextEcran],
    preset: Preset,
    durata: float,
) -> str:
    """`filter_complex`-ul complet. Ordinea intrărilor: cadre, texte, eticheta AI, audio."""
    T = preset.durata_tranzitie if preset.tranzitie != "none" else 0.0
    lungimi = lungimi_segmente(cadre, T)
    parti: list[str] = []

    for i, lungime in enumerate(lungimi):
        miscare = preset.miscari[i % len(preset.miscari)]
        cadre_video = round(lungime * FPS)
        parti.append(f"[{i}:v]{filtru_miscare(miscare, preset.intensitate_miscare, cadre_video)},trim=duration={lungime:.3f}[v{i}]")

    eticheta = "[v0]"
    if len(cadre) > 1:
        offset = 0.0
        for i in range(1, len(cadre)):
            offset += lungimi[i - 1] - T
            iesire = f"[x{i}]"
            tranzitie = preset.tranzitie if T > 0 else "fade"
            parti.append(f"{eticheta}[v{i}]xfade=transition={tranzitie}:duration={max(T, 0.04):.3f}:offset={offset:.3f}{iesire}")
            eticheta = iesire

    fade_final = max(durata - preset.fade_video, 0)
    parti.append(
        f"{eticheta}{preset.grading},fade=t=in:st=0:d={preset.fade_video},"
        f"fade=t=out:st={fade_final:.3f}:d={preset.fade_video},trim=duration={durata:.3f}[graded]"
    )

    eticheta = "[graded]"
    stil = preset.text
    y_centru = int(INALTIME * stil.pozitie_y)
    for j, text in enumerate(texte):
        intrare = len(cadre) + j
        fade = min(stil.durata_fade, (text.pana_la - text.de_la) / 2)
        parti.append(
            f"[{intrare}:v]format=rgba,"
            f"fade=t=in:st={text.de_la:.3f}:d={fade:.3f}:alpha=1,"
            f"fade=t=out:st={text.pana_la - fade:.3f}:d={fade:.3f}:alpha=1[t{j}]"
        )
        ridicare = f"{stil.ridicare_px}*max(0\\,1-(t-{text.de_la:.3f})/{fade:.3f})"
        parti.append(
            f"{eticheta}[t{j}]overlay=x=(W-w)/2:y={y_centru}-h/2+{ridicare}:"
            f"enable='between(t,{text.de_la:.3f},{text.pana_la:.3f})'[o{j}]"
        )
        eticheta = f"[o{j}]"

    intrare_ai = len(cadre) + len(texte)
    x_ai, y_ai = POZITIE_ETICHETA
    parti.append(f"{eticheta}[{intrare_ai}:v]overlay=x={x_ai}:y={y_ai},format=yuv420p[video]")

    intrare_audio = intrare_ai + 1
    fade_audio = max(durata - preset.fade_audio_final, 0)
    parti.append(
        f"[{intrare_audio}:a]atrim=duration={durata:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.3,afade=t=out:st={fade_audio:.3f}:d={preset.fade_audio_final}[audio]"
    )
    return ";".join(parti)


def construieste_comanda(
    cadre: list[CadruMontaj],
    imagini_text: list[Path],
    eticheta_ai: Path,
    audio: Path,
    start_audio: float,
    filtru: str,
    durata: float,
    iesire: Path,
) -> list[str]:
    comanda = ["ffmpeg", "-y", "-loglevel", "error"]
    for cadru in cadre:  # o singură imagine; zoompan scoate el toate cadrele video ale segmentului
        comanda += ["-i", str(cadru.imagine)]
    for imagine in [*imagini_text, eticheta_ai]:
        comanda += ["-loop", "1", "-framerate", str(FPS), "-t", f"{durata:.3f}", "-i", str(imagine)]
    comanda += ["-ss", f"{start_audio:.3f}", "-t", f"{durata:.3f}", "-i", str(audio)]
    comanda += [
        "-filter_complex", filtru,
        "-map", "[video]", "-map", "[audio]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{durata:.3f}", "-movflags", "+faststart",
        str(iesire),
    ]
    return comanda


def monteaza(
    cadre: list[CadruMontaj],
    texte: list[TextEcran],
    audio: Path,
    start_audio: float,
    durata: float,
    preset: Preset,
    iesire: Path,
) -> Path:
    """Montează clipul final 1080×1920 și întoarce calea mp4-ului."""
    if not cadre:
        raise EroareMontaj("Nu există cadre de montat.")
    log.info("Montez %d cadre, %d texte, %.1f s, preset %s → %s", len(cadre), len(texte), durata, preset.nume, iesire.name)
    with tempfile.TemporaryDirectory(prefix="montaj_") as tmp:
        folder = Path(tmp)
        imagini_text = [randeaza_text(t.text, preset.text, folder / f"text_{j}.png") for j, t in enumerate(texte)]
        eticheta_ai = randeaza_eticheta_ai(folder / "ai.png", preset.text.font)
        filtru = construieste_filtru(cadre, texte, preset, durata)
        comanda = construieste_comanda(cadre, imagini_text, eticheta_ai, audio, start_audio, filtru, durata, iesire)
        proces = subprocess.run(comanda, capture_output=True, text=True)
    if proces.returncode != 0:
        log.error("FFmpeg: %s", proces.stderr[-1500:])
        raise EroareMontaj(f"FFmpeg a eșuat: {proces.stderr[-300:]}")
    log.info("Clip gata: %s", iesire)
    return iesire
