"""Magnific prin connectorul MCP, apelat cu `claude -p`: imagini, sold, cost real.

Fiecare apel de generare face o singură imagine. Siguranța creditelor:
- `--allowedTools` permite doar tool-urile necesare (orice altceva e refuzat în modul -p);
- hook-ul `o_singura_generare` refuză al doilea `images_generate` din același proces.
"""

import json
import logging
import shlex
import sys
import tempfile
import threading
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
    """Generarea sau citirea din Magnific a eșuat."""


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


def parametri_generare(prompt: str, referinta: str | None) -> dict:
    s = setari()
    parametri: dict = {"prompt": prompt, "mode": s.model_imagine, "aspectRatio": "9:16", "count": 1}
    if s.rezolutie_imagine:
        parametri["resolution"] = s.rezolutie_imagine
    if referinta:
        parametri["references"] = [{"type": "image", "identifier": referinta}]  # o creație e „image”; „character” = biblioteca de personaje
    return parametri


def instructiuni_generare(parametri: dict) -> str:
    return f"""Pași, în ordine:
1. Apelează {GENERARE} O SINGURĂ DATĂ, exact cu acești parametri (JSON):
{json.dumps(parametri, ensure_ascii=False, indent=2)}
2. Ia identificatorul creației din răspuns și apelează {PREFIX}creations_wait cu el,
   din nou dacă e încă în lucru, până e gata (terminal).
3. Apelează {PREFIX}creations_register_download cu identificatorul.
4. Apelează {PREFIX}creations_get cu identificatorul. URL-ul imaginii finale e `originals[].url` dacă există,
   altfel `url` (rezoluție completă, nu preview sau thumbnail).
Întoarce `identifier`, `url` și `eroare` ("" dacă totul a mers)."""


def genereaza_imagine(prompt: str, destinatie: Path, referinta: str | None = None) -> tuple[str, Path]:
    """Generează o imagine 9:16 și o descarcă lângă `destinatie`, cu extensia ei reală.

    Întoarce (identificatorul creației, calea fișierului salvat)."""
    parametri = parametri_generare(prompt, referinta)
    permise = ["images_generate", "creations_wait", "creations_register_download", "creations_get"]
    with _limita_simultan():  # cel mult `imagini_simultan_total` generări pe tot serverul
        rezultat = cere_structurat(
            SISTEM,
            instructiuni_generare(parametri),
            ImagineMagnific,
            optiuni(permise, cu_hook=True, timeout_s=setari().timeout_imagine_s),
        )
    if rezultat.eroare or not rezultat.url.startswith("http"):
        raise EroareMagnific(f"Generare eșuată ({destinatie.stem}): {rezultat.eroare or rezultat.url}")
    cale = cu_extensie_reala(descarca(rezultat.url, destinatie.with_suffix(".descarcare")))
    final = cale.rename(destinatie.with_suffix(cale.suffix))
    log.info("Imagine %s → %s", rezultat.identifier, final.name)
    return rezultat.identifier, final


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


def cu_extensie_reala(cale: Path) -> Path:
    """Redenumește fișierul după formatul lui real (JPEG → .jpg, PNG → .png, WEBP → .webp)."""
    try:
        with Image.open(cale) as imagine:
            formatul = (imagine.format or "").lower()
    except OSError as exc:
        raise EroareMagnific(f"Fișierul descărcat nu e o imagine: {cale.name}") from exc
    extensie = EXTENSII.get(formatul, f".{formatul}")
    return cale.rename(cale.with_suffix(extensie))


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


def parametri_video(slug: str, prompt: str, start: str, durata: int, rezolutie: str, cu_referinta: bool) -> dict:
    """Parametrii video_generate: imaginea planului (creație) ca prim cadru, 9:16, fără sunet."""
    parametri: dict = {
        "slug": slug,
        "prompt": prompt,
        "duration": durata,
        "resolution": rezolutie,
        "aspectRatio": "9:16",
        "withSoundEffects": False,
        "keyframes": {"start": {"type": "image", "url": start}},
    }
    if cu_referinta:  # unele modele (Seedance 2.0) cer și o referință vizuală
        parametri["references"] = [{"type": "image", "url": start}]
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
4. Apelează {PREFIX}creations_get cu identificatorul. URL-ul video-ului final e `originals[].url` dacă există
   (masterul video), altfel `url`.
Întoarce `identifier`, `url` și `eroare` ("" dacă totul a mers)."""


def genereaza_video(parametri: dict, destinatie: Path) -> tuple[str, Path]:
    """Generează un video, îl descarcă lângă `destinatie` (.mp4) și întoarce (identificator, fișier)."""
    permise = ["video_generate", "creations_wait", "creations_register_download", "creations_get"]
    with _limita_simultan():
        rezultat = cere_structurat(
            SISTEM,
            instructiuni_video(parametri),
            ImagineMagnific,
            optiuni(permise, cu_hook=True, timeout_s=setari().timeout_video_s, tool_generare=GENERARE_VIDEO),
        )
    if rezultat.eroare or not rezultat.url.startswith("http"):
        raise EroareMagnific(f"Video eșuat ({destinatie.stem}): {rezultat.eroare or rezultat.url}")
    cale = descarca(rezultat.url, destinatie.with_suffix(".mp4"))
    log.info("Video %s → %s", rezultat.identifier, cale.name)
    return rezultat.identifier, cale
