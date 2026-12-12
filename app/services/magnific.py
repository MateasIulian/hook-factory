"""Magnific prin connectorul MCP, apelat cu `claude -p`: imagini, sold, cost real.

Fiecare apel de generare face o singură imagine. Siguranța creditelor:
- `--allowedTools` permite doar tool-urile necesare (orice altceva e refuzat în modul -p);
- hook-ul `o_singura_generare` refuză al doilea `images_generate` din același proces.
"""

import json
import logging
import shlex
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
from PIL import Image

from app.config import setari
from app.models.baza import SchemaStricta
from app.services.claude import Optiuni, cere_structurat

log = logging.getLogger(__name__)

PREFIX = "mcp__claude_ai_Magnific_MCP__"
GENERARE = f"{PREFIX}images_generate"
GENERARE_VIDEO = f"{PREFIX}video_generate"
EXTENSII = {"jpeg": ".jpg", "png": ".png", "webp": ".webp"}
REINCERCARI_DESCARCARE = 3
HOOK = Path(__file__).resolve().parent.parent / "hooks" / "o_singura_generare.py"

SISTEM = """Ești un executant tehnic pentru Magnific. Urmezi exact pașii primiți, fără inițiativă.
Nu generezi nimic în afară de ce ți se cere, nu reîncerci o generare și nu inventezi valori:
raportezi doar ce întorc tool-urile. Dacă un pas eșuează, pui eroarea exactă în câmpul `eroare`."""


class ImagineMagnific(SchemaStricta):
    identifier: str
    url: str
    eroare: str


class SoldMagnific(SchemaStricta):
    credite_disponibile: int
    eroare: str


class CostMagnific(SchemaStricta):
    credite_total: int
    eroare: str


class CostSimulat(SchemaStricta):
    credite: int
    eroare: str


class CreatieInfo(SchemaStricta):
    identifier: str
    prompt: str


class CreatiiMagnific(SchemaStricta):
    creatii: list[CreatieInfo]
    eroare: str


class EroareMagnific(Exception):
    """Generarea sau citirea din Magnific a eșuat. `identificator` e creația deja plătită, dacă există."""

    def __init__(self, mesaj: str, identificator: str = "") -> None:
        super().__init__(mesaj)
        self.identificator = identificator


SEMNE_CONECTARE = ("conect", "disponibil", "toolsearch", "no matching deferred tools")


def e_problema_de_conectare(rezultat: "ImagineMagnific") -> bool:
    """Connectorul MCP nu s-a conectat: nu s-a creat nimic, deci reîncercarea e sigură."""
    return not rezultat.identifier and any(semn in rezultat.eroare.casefold() for semn in SEMNE_CONECTARE)


def optiuni(permise: list[str], cu_hook: bool, timeout_s: int, tool_generare: str = GENERARE) -> Optiuni:
    s = setari()
    return Optiuni(
        model=s.model_agent_magnific,
        effort="low",
        tools="ToolSearch",
        permise=["ToolSearch", *(PREFIX + t for t in permise)],
        mcp=True,
        setari_json=setari_hook(tool_generare) if cu_hook else None,
        timeout_s=timeout_s,
    )


def setari_hook(tool: str = GENERARE) -> str:
    """Hook PreToolUse pe tool-ul de generare (imagine sau video), cu un marcaj nou pentru fiecare proces."""
    marcaj = Path(tempfile.mkdtemp(prefix="magnific_")) / "generat"
    comanda = shlex.join([sys.executable, str(HOOK), str(marcaj)])
    hook = {"matcher": tool, "hooks": [{"type": "command", "command": comanda, "timeout": 30}]}
    return json.dumps({"hooks": {"PreToolUse": [hook]}})


def parametri_generare(
    prompt: str, referinta: str | None, *, referinte: list[str] | None = None, model: str | None = None,
    format: str = "9:16",
) -> dict:
    s = setari()
    parametri: dict = {"prompt": prompt, "mode": model or s.model_imagine, "aspectRatio": format, "count": 1}
    if s.rezolutie_imagine:
        parametri["resolution"] = s.rezolutie_imagine
    ids = [*([referinta] if referinta else []), *(referinte or [])]
    if ids:  # o creație e „image”; „character” = biblioteca de personaje
        parametri["references"] = [{"type": "image", "identifier": i} for i in ids]
    return parametri


def instructiuni_generare(parametri: dict, tool: str = GENERARE, redimensionat: bool = False) -> str:
    if redimensionat:  # imagine: câmpul `url` e randarea full-res de pe CDN; o redimensionăm noi la descărcare
        pas_4 = (f"4. Apelează {PREFIX}creations_get cu identificatorul. Întoarce câmpul `url` (randarea full-res de pe CDN),\n"
                 "   exact cum e, cu tot cu token. Niciodată `previewUrl` sau `thumbnailUrl`.")
    else:
        pas_4 = (f"4. Apelează {PREFIX}creations_get cu identificatorul. Întoarce fișierul ORIGINAL, la calitate completă:\n"
                 "   `originals[0].url` dacă există (sau `downloadUrl`); `url` doar dacă nu există niciunul și `isPreviewProxy` nu e true.\n"
                 "   Niciodată `previewUrl`, `thumbnailUrl` sau un proxy de previzualizare.")
    return _instructiuni(parametri, tool, pas_4)


def _instructiuni(parametri: dict, tool: str, pas_4: str) -> str:
    return f"""Pași, în ordine:
1. Apelează {tool} O SINGURĂ DATĂ, exact cu acești parametri (JSON):
{json.dumps(parametri, ensure_ascii=False, indent=2)}
2. Ia identificatorul creației din răspuns și apelează {PREFIX}creations_wait cu el,
   din nou dacă e încă în lucru, până e gata (terminal).
3. Apelează {PREFIX}creations_register_download cu identificatorul.
{pas_4}
Întoarce `identifier`, `url` și `eroare` ("" dacă totul a mers)."""


def genereaza_imagine(
    prompt: str, destinatie: Path, referinta: str | None = None, *, referinte: list[str] | None = None,
    model: str | None = None, format: str = "9:16",
) -> tuple[str, Path]:
    """Generează o imagine (implicit 9:16, modelul din setări) și descarcă lângă `destinatie` o copie JPEG
    la dimensiunea de lucru a formatului (`DIMENSIUNI_LOCALE`): în Magnific rămâne originalul, folosit prin identificator.

    Întoarce (identificatorul creației, calea fișierului salvat)."""
    parametri = parametri_generare(prompt, referinta, referinte=referinte, model=model, format=format)
    return _genereaza_si_descarca(GENERARE, parametri, destinatie, dimensiune=DIMENSIUNI_LOCALE.get(format))


# Copiile locale ale imaginilor: planurile la rezoluția clipului; personajul și foaia lui doar ca previzualizare
# pentru controlul de calitate (ca referințe se folosesc originalele din Magnific, prin identificator).
DIMENSIUNI_LOCALE: dict[str, tuple[int, int]] = {"9:16": (1080, 1920), "2:3": (720, 1080), "3:2": (1536, 1024)}

CHARACTER_SHEET = f"{PREFIX}images_character_sheet"


def genereaza_character_sheet(imagini: list[str], destinatie: Path) -> tuple[str, Path]:
    """Foaia de personaj Magnific (format „video”: corpul, spatele și o singură față), din fotografia lui.
    Ghidul Character Pipeline: dă modelelor de imagine și video o singură față de copiat."""
    return _genereaza_si_descarca(
        CHARACTER_SHEET, {"images": imagini, "format": "video"}, destinatie, dimensiune=DIMENSIUNI_LOCALE["3:2"]
    )


def _genereaza_si_descarca(
    tool: str, parametri: dict, destinatie: Path, verifica=None, timeout_s: int | None = None,
    dimensiune: tuple[int, int] | None = None,
) -> tuple[str, Path]:
    """Un apel de generare (imagine, foaie de personaj, finalizare de draft), apoi fișierul descărcat:
    originalul sau, cu `dimensiune`, o copie JPEG redimensionată de CDN."""
    permise = [tool.removeprefix(PREFIX), "creations_wait", "creations_register_download", "creations_get"]
    rezultat = genereaza_cu_reincercare(
        instructiuni_generare(parametri, tool, redimensionat=dimensiune is not None),
        optiuni(permise, cu_hook=True, timeout_s=timeout_s or setari().timeout_imagine_s, tool_generare=tool),
        destinatie.stem,
    )
    cale = descarca_verificat(rezultat, destinatie, verifica or verifica_imagine, dimensiune)
    log.info("%s %s → %s", tool.removeprefix(PREFIX), rezultat.identifier, cale.name)
    return rezultat.identifier, cale


FINALIZARE_DRAFT = f"{PREFIX}video_finalize_draft"


def finalizeaza_draft(draft: str, destinatie: Path, rezolutie: str = "1080p") -> tuple[str, Path]:
    """Randează în HD (același cadru) un video generat cu `resolution: "Draft"` și descarcă originalul."""
    return _genereaza_si_descarca(
        FINALIZARE_DRAFT, {"identifier": draft, "resolution": rezolutie}, destinatie, verifica_video,
        setari().timeout_video_s,
    )


def info_video(cale: Path) -> dict[str, float]:
    """Lățimea, înălțimea, bitrate-ul (Mbps) și durata unui video (ffprobe)."""
    proces = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,bit_rate:format=duration,bit_rate",
         "-of", "json", str(cale)],
        capture_output=True, text=True, check=False,
    )
    date = json.loads(proces.stdout or "{}")
    stream, format_ = (date.get("streams") or [{}])[0], date.get("format", {})
    bitrate = float(stream.get("bit_rate") or format_.get("bit_rate") or 0)
    return {
        "latime": float(stream.get("width", 0)), "inaltime": float(stream.get("height", 0)),
        "mbps": round(bitrate / 1e6, 2), "durata": float(format_.get("duration", 0)),
    }


def genereaza_cu_reincercare(instructiuni: str, optiuni_claude: Optiuni, nume: str) -> "ImagineMagnific":
    """Un apel de generare; dacă connectorul nu s-a conectat (nimic creat), reîncearcă după o pauză."""
    s = setari()
    for incercare in range(1, s.reincercari_conectare + 2):
        with _limita_simultan():  # cel mult `imagini_simultan_total` generări pe tot serverul
            rezultat = cere_structurat(SISTEM, instructiuni, ImagineMagnific, optiuni_claude)
        if not e_problema_de_conectare(rezultat) or incercare > s.reincercari_conectare:
            break
        log.warning("%s: Magnific nu s-a conectat (încercarea %d), reîncerc în %d s", nume, incercare, 15 * incercare)
        time.sleep(15 * incercare)
    if rezultat.eroare or not rezultat.url.startswith("http"):
        raise EroareMagnific(f"Generare eșuată ({nume}): {rezultat.eroare or rezultat.url}", rezultat.identifier)
    return rezultat


def cu_dimensiune(url: str, dimensiune: tuple[int, int]) -> str:
    """URL-ul CDN-ului Magnific pentru o variantă JPEG redimensionată exact la `dimensiune` (lățime, înălțime).
    Imaginile se folosesc ca referințe prin identificator, deci local ajunge o copie mică."""
    latime, inaltime = dimensiune
    return f"{url}{'&' if '?' in url else '?'}w={latime}&h={inaltime}&preview=1"


def descarca_verificat(
    rezultat: "ImagineMagnific", destinatie: Path, verifica, dimensiune: tuple[int, int] | None = None
) -> Path:
    """Descarcă (cu reîncercări) și verifică fișierul întreg; la eșec, păstrează identificatorul pentru cost.

    Cu `dimensiune`, descarcă o variantă JPEG redimensionată de CDN în locul originalului."""
    temporar = destinatie.with_suffix(".descarcare")
    url = cu_dimensiune(rezultat.url, dimensiune) if dimensiune else rezultat.url
    for incercare in range(1, REINCERCARI_DESCARCARE + 1):
        try:
            descarca(url, temporar)
            extensie = verifica(temporar)
            return temporar.rename(destinatie.with_suffix(extensie))
        except Exception as exc:  # rețea întreruptă sau fișier trunchiat
            log.warning("%s: descărcare eșuată (încercarea %d): %s", destinatie.stem, incercare, exc)
            time.sleep(3 * incercare)
    temporar.unlink(missing_ok=True)
    raise EroareMagnific(f"Nu pot descărca {destinatie.stem} ({rezultat.identifier}).", rezultat.identifier)


def verifica_imagine(cale: Path) -> str:
    """Imaginea se încarcă integral (nu e trunchiată); întoarce extensia ei reală."""
    with Image.open(cale) as imagine:
        imagine.load()
        formatul = (imagine.format or "").lower()
    return EXTENSII.get(formatul, f".{formatul}")


def verifica_video(cale: Path) -> str:
    """Video-ul are un stream video lizibil (ffprobe); întoarce .mp4."""
    proces = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(cale)],
        capture_output=True, text=True, check=False,
    )
    if "video" not in proces.stdout:
        raise EroareMagnific(f"Video ilizibil: {cale.name} ({proces.stderr[:200]})")
    return ".mp4"


_semafor: threading.BoundedSemaphore | None = None
_semafor_blocare = threading.Lock()


def _limita_simultan() -> threading.BoundedSemaphore:
    global _semafor
    with _semafor_blocare:
        if _semafor is None:
            _semafor = threading.BoundedSemaphore(setari().imagini_simultan_total)
    return _semafor


def descarca(url: str, destinatie: Path) -> Path:
    with httpx.stream("GET", url, timeout=120, follow_redirects=True) as raspuns:
        raspuns.raise_for_status()
        with destinatie.open("wb") as fisier:
            for bucata in raspuns.iter_bytes():
                fisier.write(bucata)
    return destinatie


def sold_credite() -> int:
    rezultat = cere_structurat(
        SISTEM,
        f"Apelează {PREFIX}account_balance și întoarce creditele disponibile în `credite_disponibile`.",
        SoldMagnific,
        optiuni(["account_balance"], cu_hook=False, timeout_s=180),
    )
    if rezultat.eroare:
        raise EroareMagnific(f"Nu pot citi soldul: {rezultat.eroare}")
    return rezultat.credite_disponibile


def cost_real(identificatori: list[str]) -> int:
    """Creditele efectiv taxate pentru creațiile date (creations_cost)."""
    rezultat = cere_structurat(
        SISTEM,
        f"Apelează {PREFIX}creations_cost cu creationIdentifiers={json.dumps(identificatori)} "
        "și întoarce totalul de credite taxate în `credite_total`.",
        CostMagnific,
        optiuni(["creations_cost"], cu_hook=False, timeout_s=180),
    )
    if rezultat.eroare:
        raise EroareMagnific(f"Nu pot citi costul: {rezultat.eroare}")
    return rezultat.credite_total


def prompturi_creatii(identificatori: list[str]) -> list[CreatieInfo]:
    """Promptul fiecărei creații (citire gratuită, creations_get), ca să știm ce plan e fiecare."""
    rezultat = cere_structurat(
        SISTEM,
        f"Apelează {PREFIX}creations_get cu creationIdentifiers={json.dumps(identificatori)} (citire). "
        "Pentru fiecare creație întoarce `identifier` și promptul ei complet, exact cum e salvat, în `prompt`.",
        CreatiiMagnific,
        optiuni(["creations_get"], cu_hook=False, timeout_s=240),
    )
    if rezultat.eroare:
        raise EroareMagnific(f"Nu pot citi creațiile: {rezultat.eroare}")
    return rezultat.creatii


def parametri_video(
    slug: str, prompt: str, start: str, durata: int, rezolutie: str, cu_referinta: bool, referinte: list[str] = (),
    *, din_video: bool = False, final: str | None = None,
) -> dict:
    """Parametrii video_generate: imaginea planului (creație) ca prim cadru, 9:16, fără sunet.

    `referinte`: creații în plus (ghidul Character Pipeline: fotografia personajului și foaia lui).
    `din_video`: `start` e un video generat, iar cadrul de start e ultimul lui frame (film legat).
    `final`: imaginea pe care se termină cadrul (keyframes.end; la Veo 3.1 același preț)."""
    parametri: dict = {
        "slug": slug,
        "prompt": prompt,
        "duration": durata,
        "resolution": rezolutie,
        "aspectRatio": "9:16",
        "withSoundEffects": False,
        "keyframes": {"start": {"type": "image", "url": start, **({"frame": "end"} if din_video else {})}},
    }
    if final:
        parametri["keyframes"]["end"] = {"type": "image", "url": final}
    if cu_referinta or referinte:  # unele modele (Seedance 2.0) cer și o referință vizuală
        parametri["references"] = [{"type": "image", "url": url} for url in [start, *referinte]]
    return parametri


def simuleaza_cost_video(parametri: dict) -> CostSimulat:
    """Costul exact al unei generări video, fără s-o pornească (simulate_cost e gratuit)."""
    return cere_structurat(
        SISTEM,
        f"Apelează {PREFIX}simulate_cost cu tool=\"video_generate\" și arguments exact acestea (JSON):\n"
        f"{json.dumps(parametri, ensure_ascii=False, indent=2)}\n"
        "Întoarce costul în credite în `credite` și, dacă argumentele sunt respinse, eroarea exactă în `eroare`.",
        CostSimulat,
        optiuni(["simulate_cost"], cu_hook=False, timeout_s=240),
    )


def instructiuni_video(parametri: dict) -> str:
    return f"""Pași, în ordine:
1. Apelează {GENERARE_VIDEO} O SINGURĂ DATĂ, exact cu acești parametri (JSON):
{json.dumps(parametri, ensure_ascii=False, indent=2)}
2. Ia identificatorul creației din răspuns și apelează {PREFIX}creations_wait cu el, din nou de câte ori e nevoie,
   până e gata (terminal). Generarea video poate dura până la 15 minute.
3. Apelează {PREFIX}creations_register_download cu identificatorul.
4. Apelează {PREFIX}creations_get cu identificatorul. Întoarce video-ul ORIGINAL, la calitate completă:
   `originals[0].url` dacă există (sau `downloadUrl`); `url` doar dacă nu există niciunul și `isPreviewProxy`
   nu e true (`url` e atunci un proxy re-encodat, la rezoluție și bitrate mai mici).
Întoarce `identifier`, `url` și `eroare` ("" dacă totul a mers)."""


def genereaza_video(parametri: dict, destinatie: Path) -> tuple[str, Path]:
    """Generează un video, îl descarcă lângă `destinatie` (.mp4) și întoarce (identificator, fișier)."""
    permise = ["video_generate", "creations_wait", "creations_register_download", "creations_get"]
    rezultat = genereaza_cu_reincercare(
        instructiuni_video(parametri),
        optiuni(permise, cu_hook=True, timeout_s=setari().timeout_video_s, tool_generare=GENERARE_VIDEO),
        destinatie.stem,
    )
    cale = descarca_verificat(rezultat, destinatie, verifica_video)
    log.info("Video %s → %s", rezultat.identifier, cale.name)
    return rezultat.identifier, cale


SFX = f"{PREFIX}audio_sfx_generate"


def verifica_audio(cale: Path) -> str:
    """Fișierul are un stream audio lizibil; întoarce extensia după container (.mp3, .wav, ...)."""
    proces = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=format_name", "-of", "json", str(cale)],
        capture_output=True, text=True, check=False,
    )
    date = json.loads(proces.stdout or "{}")
    if not any(st.get("codec_type") == "audio" for st in date.get("streams", [])):
        raise EroareMagnific(f"Audio ilizibil: {cale.name}")
    formatul = date.get("format", {}).get("format_name", "mp3").split(",")[0]
    return {"mp3": ".mp3", "wav": ".wav", "ogg": ".ogg", "mov": ".m4a"}.get(formatul, f".{formatul}")


def genereaza_sfx(prompt: str, durata: int, destinatie: Path) -> tuple[str, Path]:
    """Un sunet (ElevenLabs prin Magnific, ~5 credite pe secundă), descărcat ca original."""
    parametri = {"prompt": prompt, "durationSeconds": durata, "variations": 1}
    return _genereaza_si_descarca(SFX, parametri, destinatie, verifica_audio)
