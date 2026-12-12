"""Montajul FFmpeg: surse (imagini cu mișcare de cameră sau video-uri), tăieturi pe beat, grading, text, „AI”, audio.

Cu tranziții (xfade), fiecare tranziție e centrată pe granița dintre cadre (deci pe beat).
Cu tranziția T, cadrul k are lungimea:
  primul  = b1 + T/2,   din mijloc = (b[k+1] - b[k]) + T,   ultimul = (D - b[n-1]) + T/2,
iar xfade-ul k pornește la b[k] - T/2. Fără tranziții (presetul cinematic), tăieturile sunt seci.
Dacă ultimul cadru se termină înainte de D, imaginea se stinge spre negru și restul rămâne negru (cu titlul).
"""

import logging
import subprocess
import tempfile
from pathlib import Path

from app.models.idei import TextEcran
from app.models.montaj import CadruMontaj, Miscare, PistaAmbianta, Preset
from app.services.grafica import INALTIME, LATIME, randeaza_eticheta_ai, randeaza_text

log = logging.getLogger(__name__)

FPS = 30
SCALARE = 2  # imaginile se măresc de 2× înainte de zoompan, ca mișcarea să fie lină
POZITIE_ETICHETA = (40, 140)  # colțul stânga-sus, sub bara de taburi TikTok
MANA_PX = 26  # amplitudinea mișcării „cameră în mână”, pe imaginea mărită
DURATA_POP = 0.25  # secunde, animația „pop” a textului
EXTENSII_VIDEO = {".mp4", ".mov", ".webm"}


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


def cadre_video_segmente(lungimi: list[float]) -> list[int]:
    """Numărul de cadre video al fiecărui segment, rotunjit pe timpul cumulat (fără derivă la tăieturi)."""
    limite = [0.0]
    for lungime in lungimi:
        limite.append(limite[-1] + lungime)
    return [round(b * FPS) - round(a * FPS) for a, b in zip(limite, limite[1:], strict=False)]


def filtru_miscare(miscare: Miscare, intensitate: float, cadre_video: int, lina: bool = False) -> str:
    """Mișcare de cameră cu zoompan pe imaginea mărită; `on` = numărul cadrului video curent."""
    liniar = f"(on/{max(cadre_video - 1, 1)})"
    progres = f"({liniar}*{liniar}*(3-2*{liniar}))" if lina else liniar  # smoothstep: pornire și oprire line
    zoom = {
        "zoom_in": f"1+{intensitate}*{progres}",
        "zoom_out": f"{1 + intensitate}-{intensitate}*{progres}",
    }.get(miscare, f"{1 + intensitate}")
    centru_x, centru_y = "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    x = {
        "pan_stanga": f"(iw-iw/zoom)*(1-{progres})",
        "pan_dreapta": f"(iw-iw/zoom)*{progres}",
        "mana": f"{centru_x}+{MANA_PX}*sin(on*0.31)+{MANA_PX // 2}*sin(on*0.87)",
    }.get(miscare, centru_x)
    y = {
        "pan_sus": f"(ih-ih/zoom)*(1-{progres})",
        "mana": f"{centru_y}+{MANA_PX}*cos(on*0.27)+{MANA_PX // 2}*sin(on*1.13)",
    }.get(miscare, centru_y)
    return (
        f"scale={LATIME * SCALARE}:{INALTIME * SCALARE},"
        f"zoompan=z='{zoom}':x='{x}':y='{y}':d={cadre_video}:s={LATIME}x{INALTIME}:fps={FPS},"
        f"setsar=1,format=yuv420p"
    )


def durata_tranzitie(preset: Preset) -> float:
    return preset.durata_tranzitie if preset.tranzitie != "none" else 0.0


def construieste_filtru(
    cadre: list[CadruMontaj],
    texte: list[TextEcran],
    preset: Preset,
    durata: float,
    ambianta: list[PistaAmbianta] = (),
    zoom: float = 1.0,
    pozitii: dict[int, float] | None = None,
) -> str:
    """`filter_complex`-ul complet. Ordinea intrărilor: cadre, texte, eticheta AI, audio.

    `zoom` > 1: zoom digital fix, cu crop-ul lipit sus (fețele coboară spre mijloc).
    `pozitii`: textul j → centrul lui pe verticală (fracție din înălțime), peste poziția presetului."""
    parti = _segmente(cadre, preset)
    parti.append(_legatura(cadre, preset))
    if zoom > 1:
        parti.append(f"[legat]crop=iw/{zoom}:ih/{zoom}:(iw-ow)/2:0,scale={LATIME}:{INALTIME},setsar=1[incadrat]")
    parti.append(_grading(preset, durata, min(cadre[-1].pana_la, durata), "[incadrat]" if zoom > 1 else "[legat]"))
    eticheta = "[graded]"
    for j, text in enumerate(texte):
        pozitie = (pozitii or {}).get(j)
        stil = preset.model_copy(update={"text": preset.text.model_copy(update={"pozitie_y": pozitie})}) if pozitie else preset
        filtre, eticheta = _text(j, len(cadre) + j, text, stil, eticheta)
        parti += filtre
    parti.append(_eticheta_ai(eticheta, len(cadre) + len(texte)))
    parti.append(_audio(len(cadre) + len(texte) + 1, preset, durata, ambianta))
    return ";".join(parti)


def este_video(cale: Path) -> bool:
    return cale.suffix.lower() in EXTENSII_VIDEO


def filtru_video(cadre_video: int) -> str:
    """O bucată din video-ul planului: 1080×1920 umplut și decupat, 30 fps, exact `cadre_video` cadre;
    dacă video-ul e mai scurt, ultimul cadru rămâne pe ecran."""
    return (
        f"scale={LATIME}:{INALTIME}:force_original_aspect_ratio=increase,crop={LATIME}:{INALTIME},"
        f"fps={FPS},setsar=1,format=yuv420p,tpad=stop_mode=clone:stop=-1,trim=end_frame={cadre_video},setpts=PTS-STARTPTS"
    )


def _segmente(cadre: list[CadruMontaj], preset: Preset) -> list[str]:
    lungimi = lungimi_segmente(cadre, durata_tranzitie(preset))
    segmente = []
    for i, (cadru, n) in enumerate(zip(cadre, cadre_video_segmente(lungimi), strict=True)):
        if este_video(cadru.imagine):
            filtru = filtru_video(n)
        else:
            filtru = filtru_miscare(preset.miscari[i % len(preset.miscari)], preset.intensitate_miscare, n, preset.miscare_lina)
        segmente.append(f"[{i}:v]{filtru}[v{i}]")
    return segmente


def _legatura(cadre: list[CadruMontaj], preset: Preset) -> str:
    """Segmentele unite: tăieturi seci (concat) sau tranziții xfade centrate pe granițe."""
    intrari = "".join(f"[v{i}]" for i in range(len(cadre)))
    T = durata_tranzitie(preset)
    if T == 0 or len(cadre) == 1:
        return f"{intrari}concat=n={len(cadre)}:v=1:a=0[legat]"

    lungimi = lungimi_segmente(cadre, T)
    parti, eticheta, offset = [], "[v0]", 0.0
    for i in range(1, len(cadre)):
        offset += lungimi[i - 1] - T
        iesire = "[legat]" if i == len(cadre) - 1 else f"[x{i}]"
        parti.append(f"{eticheta}[v{i}]xfade=transition={preset.tranzitie}:duration={T:.3f}:offset={offset:.3f}{iesire}")
        eticheta = iesire
    return ";".join(parti)


def _grading(preset: Preset, durata: float, sfarsit_imagine: float, intrare: str = "[legat]") -> str:
    """Grading-ul presetului, apoi halation (luminile puternice, estompate și calde, adăugate în „screen”),
    grain fin și fade-ul final spre negru (singura tranziție lină). Dacă imaginea se termină înainte de
    `durata`, restul e negru."""
    negru = durata - sfarsit_imagine
    prelungire = f"tpad=stop_mode=add:stop_duration={negru:.3f}:color=black," if negru > 1 / FPS else ""
    fade = min(preset.fade_final, sfarsit_imagine)
    stingere = f"fade=t=out:st={sfarsit_imagine - fade:.3f}:d={fade:.3f}," if fade > 0 else ""
    finisaj = f"{stingere}{prelungire}trim=duration={durata:.3f}"
    grain = f"noise=c0s={preset.grain}:c0f=t+u," if preset.grain else ""
    grading = f"{preset.grading}," if preset.grading else ""  # ugc: fără grading, imaginea rămâne ca de telefon
    if not preset.halation:
        return f"{intrare}{grading}{grain}{finisaj}[graded]"
    return (
        f"{intrare}{preset.grading},split[baza][lumini];"
        f"[lumini]curves=all='0/0 0.72/0 1/1',gblur=sigma=14,"
        f"colorchannelmixer=rr=1:gg=0.42:bb=0.2[halo];"
        f"[baza][halo]blend=all_mode=screen:all_opacity={preset.halation},{grain}{finisaj}[graded]"
    )


def _text(j: int, intrare: int, text: TextEcran, preset: Preset, eticheta: str) -> tuple[list[str], str]:
    """Textul j suprapus peste `eticheta`, cu animația presetului; întoarce filtrele și noua etichetă."""
    stil = preset.text
    a, b = text.de_la, text.pana_la
    fade = min(stil.durata_fade, (b - a) / 2)
    y_centru = int(INALTIME * stil.pozitie_y)
    alfa = f"fade=t=in:st={a:.3f}:d={fade:.3f}:alpha=1,fade=t=out:st={b - fade:.3f}:d={fade:.3f}:alpha=1"

    if stil.animatie == "pop":
        # „ease-out back”: de la 50% la ~105%, apoi 100%, în DURATA_POP secunde
        p = f"clip((t-{a:.3f})/{DURATA_POP}\\,0\\,1)"
        s = f"(0.5+0.5*(1+2.70158*pow({p}-1\\,3)+1.70158*pow({p}-1\\,2)))"
        pregatire = f"[{intrare}:v]format=rgba,{alfa},scale=w='trunc(iw*{s}/2)*2':h='trunc(ih*{s}/2)*2':eval=frame[t{j}]"
        y = f"{y_centru}-h/2"
    else:
        pregatire = f"[{intrare}:v]format=rgba,{alfa}[t{j}]"
        y = f"{y_centru}-h/2+{stil.ridicare_px}*max(0\\,1-(t-{a:.3f})/{fade:.3f})"

    suprapunere = f"{eticheta}[t{j}]overlay=x=(W-w)/2:y={y}:enable='between(t,{a:.3f},{b:.3f})'[o{j}]"
    return [pregatire, suprapunere], f"[o{j}]"


def _eticheta_ai(eticheta: str, intrare: int) -> str:
    x, y = POZITIE_ETICHETA
    return f"{eticheta}[{intrare}:v]overlay=x={x}:y={y},format=yuv420p[video]"


def _audio(intrare: int, preset: Preset, durata: float, ambianta: list[PistaAmbianta] = ()) -> str:
    """Muzica (intrarea `intrare`) și, după ea, pistele de ambianță, fiecare la locul și volumul ei, sub muzică."""
    fade = max(durata - preset.fade_audio_final, 0)
    muzica = (
        f"[{intrare}:a]atrim=duration={durata:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.3,afade=t=out:st={fade:.3f}:d={preset.fade_audio_final}"
    )
    if not ambianta:
        return muzica + "[audio]"
    parti = [muzica + "[muzica]"]
    for k, pista in enumerate(ambianta, start=1):
        lungime = min(pista.pana_la, durata) - pista.de_la
        intarziere = round(pista.de_la * 1000)
        parti.append(
            f"[{intrare + k}:a]atrim=duration={lungime:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={pista.fade_in:.2f},afade=t=out:st={max(lungime - pista.fade_out, 0):.3f}:d={pista.fade_out:.2f},"
            f"volume={pista.volum:.3f},adelay={intarziere}:all=1[amb{k}]"
        )
    intrari = "[muzica]" + "".join(f"[amb{k}]" for k in range(1, len(ambianta) + 1))
    parti.append(f"{intrari}amix=inputs={len(ambianta) + 1}:normalize=0:duration=first[audio]")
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
    ambianta: list[PistaAmbianta] = (),
) -> list[str]:
    comanda = ["ffmpeg", "-y", "-loglevel", "error"]
    for cadru in cadre:
        if este_video(cadru.imagine):  # momentul tăieturii din video-ul planului
            comanda += ["-ss", f"{cadru.inceput_sursa:.3f}", "-i", str(cadru.imagine)]
        else:  # o singură imagine; zoompan scoate el toate cadrele video ale segmentului
            comanda += ["-i", str(cadru.imagine)]
    for imagine in [*imagini_text, eticheta_ai]:
        comanda += ["-loop", "1", "-framerate", str(FPS), "-t", f"{durata:.3f}", "-i", str(imagine)]
    comanda += ["-ss", f"{start_audio:.3f}", "-t", f"{durata:.3f}", "-i", str(audio)]
    for pista in ambianta:
        comanda += ["-i", str(pista.fisier)]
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
    ambianta: list[PistaAmbianta] = (),
    zoom: float = 1.0,
    pozitii: dict[int, float] | None = None,
) -> Path:
    """Montează clipul final 1080×1920 și întoarce calea mp4-ului; `ambianta` se mixează sub muzică."""
    if not cadre:
        raise EroareMontaj("Nu există cadre de montat.")
    log.info("Montez %d cadre, %d texte, %.1f s, preset %s → %s", len(cadre), len(texte), durata, preset.nume, iesire.name)
    with tempfile.TemporaryDirectory(prefix="montaj_") as tmp:
        folder = Path(tmp)
        imagini_text = [randeaza_text(t.text, preset.text, folder / f"text_{j}.png") for j, t in enumerate(texte)]
        eticheta_ai = randeaza_eticheta_ai(folder / "ai.png", preset.text.font)
        filtru = construieste_filtru(cadre, texte, preset, durata, ambianta, zoom, pozitii)
        comanda = construieste_comanda(cadre, imagini_text, eticheta_ai, audio, start_audio, filtru, durata, iesire, ambianta)
        proces = subprocess.run(comanda, capture_output=True, text=True)
    if proces.returncode != 0:
        log.error("FFmpeg: %s", proces.stderr[-1500:])
        raise EroareMontaj(f"FFmpeg a eșuat: {proces.stderr[-300:]}")
    log.info("Clip gata: %s", iesire)
    return iesire
