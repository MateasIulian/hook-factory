"""Setările aplicației, citite din .env și din variabilele de mediu."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

RADACINA = Path(__file__).resolve().parent.parent


class Setari(BaseSettings):
    model_config = SettingsConfigDict(env_file=RADACINA / ".env", extra="ignore")

    magnific_api_key: str = ""
    pixabay_api_key: str = ""
    elevenlabs_api_key: str = ""

    # Calea către Claude Code (`claude`, `claude.exe` sau `claude.cmd`), din CLAUDE_CLI_PATH (sau vechiul CLAUDE_CLI).
    # Gol = căutare automată: PATH, apoi locurile obișnuite de instalare (Mac, Linux, Windows).
    claude_cli: str = Field("", validation_alias=AliasChoices("CLAUDE_CLI_PATH", "CLAUDE_CLI"))
    timeout_claude_s: int = 600  # ideile cu autoverificare (ciornă, note, rescriere) durează mai mult

    # Modul cu cheie API (serverul fără Claude Code): dacă ANTHROPIC_API_KEY e setată, apelurile fără tool-uri
    # merg prin SDK-ul Anthropic; SecretStr: cheia nu apare în repr, în loguri sau în erori.
    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_fallbacks: bool = True  # la refuz, API-ul reia cererea pe alt model (beta); ANTHROPIC_FALLBACKS=false

    # Mac-ul ca server de generare (README): site-ul colegului apelează serverul din rețea sau printr-un tunel
    hook_api_key: str = ""  # cerut în header-ul X-API-Key pe rutele care cheltuie credite; gol = acele rute sunt închise
    public_base_url: str = ""  # ex. http://172.20.10.8:8000; gol = adresa din cerere
    cors_origins: str = ""  # adresele site-ului, separate prin virgulă; gol = orice adresă

    dir_piese: Path = RADACINA / "piese"
    dir_output: Path = RADACINA / "output"

    max_mb_piesa: int = 30

    model_whisper: str = "large-v3-turbo"
    limba_versuri: str | None = None  # None = Whisper detectează limba

    model_idei: str = "claude-sonnet-5-5"
    effort_idei: str = "medium"
    model_control: str = "claude-opus-5-5"  # controlul de calitate al planurilor video (vede cadrele)
    effort_control: str = "high"
    timeout_control_s: int = 900

    # Magnific prin connectorul MCP (claude -p)
    model_agent_magnific: str = "claude-sonnet-5-5"
    model_imagine: str = "imagen-nano-banana-3"
    rezolutie_imagine: str | None = "2k"  # implicita Magnific dă 756×1344 la același preț
    cost_credite_imagine: int = 65  # simulate_cost 12.12.2026, 9:16, 2k (1k = 50, 4k = 145)
    cost_credite_sheet: int = 145  # images_character_sheet (simulate_cost, 12.12)
    limita_credite_job: int = 16000  # 12.12: ridicată pentru filmul erou la 1080p (~15.450)
    planuri_pe_20s: int = 6  # planuri video de ~5 s; ritmul rapid vine din montaj
    imagini_in_paralel: int = 6  # pe job
    imagini_simultan_total: int = 12  # pe tot serverul (limita Magnific: 24)
    joburi_in_paralel: int = 5
    timeout_imagine_s: int = 420
    reincercari_conectare: int = 2  # dacă connectorul Magnific nu se conectează (nimic generat)
    # Video (etapa film): modelul se alege automat pe plan (app/services/film.py, MODELE_VIDEO)
    model_video_natural: str = "veo-3.1"  # planurile cu acțiune naturală
    model_video_cheie: str = "seedance-2.5"  # momentul-cheie + cel mult un plan spectaculos (original 720p, 4:4:4)
    planuri_spectaculoase_max: int = 1
    durata_video_s: int = 5  # minimul cerut de la un video (se rotunjește la duratele permise de model)
    timeout_video_s: int = 1500


@lru_cache
def setari() -> Setari:
    return Setari()
