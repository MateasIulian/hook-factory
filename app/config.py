"""Setările aplicației, citite din .env și din variabilele de mediu."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

RADACINA = Path(__file__).resolve().parent.parent


class Setari(BaseSettings):
    model_config = SettingsConfigDict(env_file=RADACINA / ".env", extra="ignore")

    magnific_api_key: str = ""
    pixabay_api_key: str = ""
    elevenlabs_api_key: str = ""

    claude_cli: str = ""  # gol = căutare automată (PATH, apoi extensia VS Code)
    timeout_claude_s: int = 240

    dir_piese: Path = RADACINA / "piese"
    dir_output: Path = RADACINA / "output"

    max_mb_piesa: int = 30

    model_whisper: str = "large-v3-turbo"
    limba_versuri: str | None = None  # None = Whisper detectează limba

    model_idei: str = "claude-sonnet-5-5"
    effort_idei: str = "medium"

    # Magnific prin connectorul MCP (claude -p)
    model_agent_magnific: str = "claude-sonnet-5-5"
    model_imagine: str = "imagen-nano-banana-3"
    rezolutie_imagine: str | None = "2k"  # implicita Magnific dă 756×1344 la același preț
    cost_credite_imagine: int = 65  # simulate_cost 12.12.2026, 9:16, 2k (1k = 50, 4k = 145)
    limita_credite_job: int = 15000  # 12.12: ridicată pentru film cu Seedance 2.0
    planuri_pe_20s: int = 6  # planuri video de ~5 s; ritmul rapid vine din montaj
    imagini_in_paralel: int = 6  # pe job
    imagini_simultan_total: int = 12  # pe tot serverul (limita Magnific: 24)
    joburi_in_paralel: int = 5
    timeout_imagine_s: int = 420
    reincercari_conectare: int = 2  # dacă connectorul Magnific nu se conectează (nimic generat)
    # Video (etapa film): modelul se alege după testul comparativ
    model_video: str = "bytedance-seedance-pro-2.0"  # ales 12.12 după testul comparativ (urmează mai bine regia)
    rezolutie_video: str = "720p"
    durata_video_s: int = 5  # minimum; planurile cu tăieturi mai lungi primesc video mai lung
    durata_video_max_s: int = 15  # Seedance 2.0: 4–15 s
    cost_credite_video: int = 1400  # simulate_cost 12.12, Seedance 2.0, 5 s, 720p (Kling 2.5 1080p: 325)
    video_cu_referinta: bool = False  # Seedance 2.0 a acceptat doar keyframes.start în simulare
    timeout_video_s: int = 1500


@lru_cache
def setari() -> Setari:
    return Setari()
