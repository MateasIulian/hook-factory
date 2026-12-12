"""Apelul către Claude prin Claude Code în mod non-interactiv (`claude -p`), pe abonament.

Răspunsul e structurat: trimitem schema JSON a unui model Pydantic (`--json-schema`),
iar Claude Code întoarce obiectul validat în câmpul `structured_output`.
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.config import setari

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
Rulare = Callable[..., subprocess.CompletedProcess[str]]

CAUTARE_VSCODE = "anthropic.claude-code-*/resources/native-binary/claude"


class EroareClaude(Exception):
    """Claude nu a putut da un răspuns valid."""


def gaseste_cli() -> str:
    """Calea către `claude`: din setări, din PATH sau din extensia VS Code (cea mai nouă)."""
    if setari().claude_cli:
        return setari().claude_cli
    if gasit := shutil.which("claude"):
        return gasit
    extensii = sorted((Path.home() / ".vscode" / "extensions").glob(CAUTARE_VSCODE))
    if extensii:
        return str(extensii[-1])
    raise EroareClaude("Nu găsesc Claude Code (`claude`). Setează CLAUDE_CLI în .env.")


def comanda(cli: str, sistem: str, schema: type[BaseModel]) -> list[str]:
    s = setari()
    return [
        cli, "-p",
        "--output-format", "json",
        "--model", s.model_idei,
        "--effort", s.effort_idei,
        "--tools", "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--system-prompt", sistem,
        "--json-schema", json.dumps(schema.model_json_schema(), ensure_ascii=False),
    ]


def mediu_abonament() -> dict[str, str]:
    """Mediul procesului fără chei API, ca apelul să meargă sigur pe abonament."""
    return {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}


def cere_structurat(sistem: str, mesaj: str, schema: type[T], rulare: Rulare = subprocess.run) -> T:
    """Trimite `mesaj` (prin stdin) și întoarce răspunsul validat după `schema`."""
    log.info("Cer de la %s prin claude -p: %s", setari().model_idei, schema.__name__)
    try:
        proces = rulare(
            comanda(gaseste_cli(), sistem, schema),
            input=mesaj,
            capture_output=True,
            text=True,
            timeout=setari().timeout_claude_s,
            cwd=tempfile.gettempdir(),  # departe de CLAUDE.md-ul proiectului
            env=mediu_abonament(),
        )
    except subprocess.TimeoutExpired as exc:
        raise EroareClaude(f"claude -p a depășit {setari().timeout_claude_s} s.") from exc
    except OSError as exc:
        raise EroareClaude(f"Nu pot porni claude -p: {exc}") from exc

    return citeste_rezultat(proces, schema)


def citeste_rezultat(proces: subprocess.CompletedProcess[str], schema: type[T]) -> T:
    try:
        rezultat = json.loads(proces.stdout)
    except json.JSONDecodeError as exc:
        detalii = (proces.stderr or proces.stdout or "")[:300]
        raise EroareClaude(f"claude -p a ieșit cu codul {proces.returncode}: {detalii}") from exc

    if rezultat.get("is_error") or rezultat.get("subtype") != "success":
        raise EroareClaude(f"claude -p a raportat o eroare: {str(rezultat.get('result'))[:300]}")
    if rezultat.get("structured_output") is None:
        raise EroareClaude("claude -p nu a întors structured_output.")
    try:
        obiect = schema.model_validate(rezultat["structured_output"])
    except ValidationError as exc:
        raise EroareClaude(f"Răspuns în afara schemei: {exc}") from exc

    log.info("Răspuns primit în %s ms (cost echivalent API: %s $)", rezultat.get("duration_ms"), rezultat.get("total_cost_usd"))
    return obiect
