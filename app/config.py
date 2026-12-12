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

    model_idei: str = "claude-sonnet-5-5"
    effort_idei: str = "medium"


@lru_cache
def setari() -> Setari:
    return Setari()
