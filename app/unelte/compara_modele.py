"""Comparația de modele video pe un storyboard UGC: același concept, același montaj, trei modele.

- Veo 3.1: imaginile din storyboard ca prim cadru, câte un video pe cadru.
- Seedance 2.5: o singură generare multi-shot, din text, cu foaia personajului ca referință „character”.
- Gemini Omni 1.2 Flash: din text, câte un video pe cadru, cu foaia personajului ca referință „character”.

Toate la 9:16 și 720p, fără sunetul modelului; montajul (tăieturi, text TikTok, eticheta AI, audio din piesă) e același.
Rularea e idempotentă: ce e deja generat se păstrează, deci o reluare face doar ce lipsește.

    python -m app.unelte.compara_modele <storyboard_job> <prompturi.json> [--fara veo:1,...]
"""

import argparse
import json
import logging
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from app.config import setari
from app.models.idei import IdeeSalvata
from app.models.montaj import CadruMontaj
from app.services import joburi, magnific, stocare
from app.services.clip import monteaza_idee
from app.services.grafica import randeaza_text
from app.services.montaj import monteaza
from app.services.presete import preset_pentru

log = logging.getLogger(__name__)

DURATA_VEO = 8
DURATA_TEXT = 7  # Seedance multi-shot și Gemini Omni: câte 7 s pe cadru
REZOLUTIE = "720p"
ETICHETE = {"veo": "Veo 3.1", "seedance": "Seedance 2.5", "omni": "Gemini Omni 1.2 Flash"}


def parametri_veo(prompt: str, start: str) -> dict:
    return magnific.parametri_video("google-veo3_1", prompt, start, DURATA_VEO, REZOLUTIE, False)


def parametri_seedance(prompturi: list[str], foaie: str) -> dict:
    """Un singur video multi-shot: câte un cadru de DURATA_TEXT secunde pe prompt, cameră „handheld”."""
    return {
        "slug": "bytedance-seedance-pro-2.5",
        "duration": DURATA_TEXT * len(prompturi),
        "resolution": REZOLUTIE,
        "aspectRatio": "9:16",
        "withSoundEffects": False,
        "promptMode": "manual",
        "multi_prompt": [
            {"index": i, "duration": DURATA_TEXT, "prompt": p, "cameraMotion": "handheld"}
            for i, p in enumerate(prompturi, start=1)
        ],
        "references": [{"type": "character", "url": foaie}],
    }


def parametri_omni(prompt: str, foaie: str) -> dict:
    return {
        "slug": "gemini-omni-1_2-flash",
        "prompt": prompt,
        "duration": DURATA_TEXT,
        "resolution": REZOLUTIE,
        "aspectRatio": "9:16",
        "references": [{"type": "character", "url": foaie}],
    }


def genereaza_daca_lipseste(parametri: dict, destinatie: Path) -> Path:
    """Video-ul `destinatie`.mp4; generat doar dacă nu există deja (reluare fără credite în plus)."""
    if (fisier := destinatie.with_suffix(".mp4")).is_file():
        return fisier
    identificator, fisier = magnific.genereaza_video(parametri, destinatie)
    (destinatie.parent / f"{destinatie.name}.id").write_text(identificator, encoding="utf-8")
    return fisier


def cadre_multishot(salvata: IdeeSalvata, video: Path, durata_cadru: float) -> list[CadruMontaj]:
    """Tăieturile montajului dintr-un video multi-shot: tăietura planului k ia mijlocul cadrului k din video."""
    rezultat = []
    for c in salvata.idee.cadre:
        lungime = c.pana_la - c.de_la
        start = (c.plan - 1) * durata_cadru + max(durata_cadru - lungime, 0) / 2
        rezultat.append(CadruMontaj(imagine=video, de_la=c.de_la, pana_la=c.pana_la, inceput_sursa=round(start, 3)))
    return rezultat


def monteaza_multishot(salvata: IdeeSalvata, video: Path, iesire: Path) -> Path:
    return monteaza(
        cadre=cadre_multishot(salvata, video, DURATA_TEXT),
        texte=salvata.idee.text_ecran,
        audio=stocare.cale_audio(salvata.piesa_id),
        start_audio=salvata.fragment.start,
        durata=float(salvata.durata),
        preset=preset_pentru(salvata.format),
        iesire=iesire,
    )


def comparatie(clipuri: dict[str, Path], iesire: Path, font: str) -> Path:
    """Clipurile unul lângă altul (540×960 fiecare), cu numele modelului deasupra; audio din primul."""
    nume = list(clipuri)
    with tempfile.TemporaryDirectory(prefix="comparatie_") as tmp:
        etichete = []
        for n in nume:
            stil = preset_pentru("ugc").text.model_copy(update={"marime": 44, "font": font, "max_randuri": 1})
            etichete.append(randeaza_text(ETICHETE[n], stil, Path(tmp) / f"{n}.png"))
        intrari = [x for n in nume for x in ("-i", str(clipuri[n]))] + [x for e in etichete for x in ("-i", str(e))]
        k = len(nume)
        filtre = [f"[{i}:v]scale=540:960,setsar=1[v{i}]" for i in range(k)]
        filtre += [f"[{k + i}:v]scale=500:-1[e{i}]" for i in range(k)]
        filtre += [f"[v{i}][e{i}]overlay=x=(W-w)/2:y=H-h-40[o{i}]" for i in range(k)]
        filtre.append("".join(f"[o{i}]" for i in range(k)) + f"hstack=inputs={k}[video]")
        comanda = ["ffmpeg", "-v", "error", "-y", *intrari, "-filter_complex", ";".join(filtre),
                   "-map", "[video]", "-map", "0:a", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                   "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(iesire)]
        subprocess.run(comanda, check=True)
    return iesire


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("storyboard")
    parser.add_argument("prompturi", type=Path, help="JSON: {veo: [..], text: [..]}, câte un prompt pe cadru")
    parser.add_argument("--fara", default="", help="cadre amânate, ex. veo:1")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    storyboard = joburi.citeste(args.storyboard)
    salvata = stocare.citeste_idee(storyboard.idee_id)
    foaie = stocare.citeste_personaj(salvata.piesa_id, salvata.idee.idee_id, "sheet")[0]
    prompturi = json.loads(args.prompturi.read_text("utf-8"))
    amanate = {tuple(x.split(":")) for x in args.fara.split(",") if x}
    folder = setari().dir_output / "ugc_nota_terasa"
    numar = len(salvata.idee.planuri)

    sarcini = {}
    for n in range(1, numar + 1):
        if ("veo", str(n)) not in amanate:
            start = storyboard.planuri_ids[n]
            sarcini[f"veo {n}"] = partial(genereaza_daca_lipseste, parametri_veo(prompturi["veo"][n - 1], start),
                                          folder / "veo" / f"video_{n:02d}")
        sarcini[f"omni {n}"] = partial(genereaza_daca_lipseste, parametri_omni(prompturi["text"][n - 1], foaie),
                                       folder / "omni" / f"video_{n:02d}")
    sarcini["seedance"] = partial(genereaza_daca_lipseste, parametri_seedance(prompturi["text"], foaie),
                                  folder / "seedance" / "video_multishot")
    for sub in ("veo", "omni", "seedance"):
        (folder / sub).mkdir(parents=True, exist_ok=True)

    with ThreadPoolExecutor(max_workers=len(sarcini)) as executor:
        viitoare = {nume: executor.submit(sarcina) for nume, sarcina in sarcini.items()}
        for nume, viitor in viitoare.items():
            try:
                print(f"GATA {nume}: {viitor.result()}", flush=True)
            except Exception as exc:
                print(f"EROARE {nume}: {exc}", flush=True)

    clipuri: dict[str, Path] = {}
    for sub in ("veo", "omni"):
        surse = [folder / sub / f"video_{n:02d}.mp4" for n in range(1, numar + 1)]
        if all(s.is_file() for s in surse):
            clipuri[sub] = shutil.copyfile(monteaza_idee(salvata, surse, folder / sub / "clip.mp4"), folder / f"clip_{sub}.mp4")
    if (multi := folder / "seedance" / "video_multishot.mp4").is_file():
        clipuri["seedance"] = shutil.copyfile(monteaza_multishot(salvata, multi, folder / "seedance" / "clip.mp4"),
                                              folder / "clip_seedance.mp4")
    for nume, clip in clipuri.items():
        print(f"CLIP {nume}: {clip}", flush=True)
    ordine = [n for n in ("veo", "seedance", "omni") if n in clipuri]
    if len(ordine) == 3:
        print("COMPARATIE", comparatie({n: clipuri[n] for n in ordine}, folder / "comparatie.mp4",
                                      preset_pentru("ugc").text.font), flush=True)


if __name__ == "__main__":
    main()
