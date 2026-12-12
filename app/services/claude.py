"""Apelul către Claude prin Claude Code în mod non-interactiv (`claude -p`), pe abonament.

Răspunsul e structurat: trimitem schema JSON a unui model Pydantic (`--json-schema`),
iar Claude Code întoarce obiectul validat în câmpul `structured_output`.
Același apel servește și ideile (fără tool-uri) și Magnific (doar tool-urile MCP permise).
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.config import setari

log = logging.getLogger(__name__)

Rulare = Callable[..., subprocess.CompletedProcess[str]]

CAUTARE_VSCODE = "anthropic.claude-code-*/resources/native-binary/claude"  # macOS / Linux
CAUTARE_VSCODE_WINDOWS = "anthropic.claude-code-*/resources/native-binary/claude.exe"


class EroareClaude(Exception):
    """Claude nu a putut da un răspuns valid."""


@dataclass(frozen=True)
class Optiuni:
    """Cum pornește `claude -p`: model, tool-uri, MCP, hook-uri."""

    model: str
    effort: str
    tools: str = ""  # tool-urile încorporate disponibile; "" = niciunul
    permise: list[str] = field(default_factory=list)  # --allowedTools
    mcp: bool = False  # True: încarcă connectorii claude.ai (Magnific) și așteaptă conectarea
    setari_json: str | None = None  # --settings (hook-uri)
    directoare: list[str] = field(default_factory=list)  # --add-dir: foldere pe care le poate citi (ex. cadre)
    timeout_s: int = 240


def optiuni_idei() -> Optiuni:
    s = setari()
    return Optiuni(model=s.model_idei, effort=s.effort_idei, timeout_s=s.timeout_claude_s)


def gaseste_cli() -> str:
    """Calea către `claude`: din setări, din PATH sau din extensia VS Code (cea mai nouă)."""
    if setari().claude_cli:
        return setari().claude_cli
    # pe Windows, `claude.exe` (instalarea nativă) înaintea lui `claude.cmd` (npm); `which` folosește PATHEXT
    for nume in ("claude.exe", "claude") if os.name == "nt" else ("claude",):
        if gasit := shutil.which(nume):
            return gasit
    for cale in locuri_obisnuite():
        if cale.is_file():
            return str(cale)
    raise EroareClaude("Nu găsesc Claude Code (`claude`). Pune calea lui în .env, la CLAUDE_CLI_PATH.")


def locuri_obisnuite() -> list[Path]:
    """Unde se instalează de obicei Claude Code, în afara PATH-ului: instalarea nativă, npm și extensia VS Code."""
    acasa = Path.home()
    extensii = acasa / ".vscode" / "extensions"
    if os.name == "nt":
        appdata = Path(os.environ.get("APPDATA", acasa / "AppData" / "Roaming"))
        return [acasa / ".local" / "bin" / "claude.exe", appdata / "npm" / "claude.cmd",
                *sorted(extensii.glob(CAUTARE_VSCODE_WINDOWS), reverse=True)]
    return [acasa / ".local" / "bin" / "claude", acasa / ".claude" / "local" / "claude",
            *sorted(extensii.glob(CAUTARE_VSCODE), reverse=True)]


def comanda(cli: str, fisier_sistem: Path, schema: type[BaseModel], optiuni: Optiuni) -> list[str]:
    """Argumentele lui `claude -p`. Promptul de sistem vine dintr-un fișier, iar schema e JSON doar cu ASCII:
    pe Windows, `claude.cmd` trece prin cmd.exe, care strică argumentele pe mai multe rânduri și diacriticele."""
    cmd = [
        cli, "-p",
        "--output-format", "json",
        "--model", optiuni.model,
        "--effort", optiuni.effort,
        "--tools", optiuni.tools,
        "--no-session-persistence",
        "--system-prompt-file", str(fisier_sistem),
        "--json-schema", json.dumps(schema.model_json_schema(), ensure_ascii=True),
    ]
    if not optiuni.mcp:
        cmd.append("--strict-mcp-config")
    if optiuni.permise:
        cmd += ["--allowedTools", *optiuni.permise]
    if optiuni.setari_json:
        cmd += ["--setting-sources", "", "--settings", optiuni.setari_json]
    for director in optiuni.directoare:
        cmd += ["--add-dir", director]
    return cmd


def mediu(optiuni: Optiuni) -> dict[str, str]:
    """Mediul procesului: fără chei API (sigur pe abonament); cu MCP, așteaptă conectorii."""
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    if optiuni.mcp:
        env |= {"MCP_CONNECTION_NONBLOCKING": "0", "MCP_TIMEOUT": "90000"}
    return env


def cere_structurat[T: BaseModel](
    sistem: str,
    mesaj: str,
    schema: type[T],
    optiuni: Optiuni | None = None,
    rulare: Rulare = subprocess.run,
) -> T:
    """Trimite `mesaj` (prin stdin) și întoarce răspunsul validat după `schema`."""
    optiuni = optiuni or optiuni_idei()
    log.info("claude -p (%s, %s) → %s", optiuni.model, optiuni.effort, schema.__name__)
    with tempfile.TemporaryDirectory(prefix="claude_") as tmp:
        fisier_sistem = Path(tmp) / "sistem.txt"
        fisier_sistem.write_text(sistem, encoding="utf-8")
        try:
            proces = rulare(
                comanda(gaseste_cli(), fisier_sistem, schema, optiuni),
                input=mesaj,
                capture_output=True,
                text=True,
                encoding="utf-8",  # explicit: pe Windows, implicitul e cp1252 și pierde diacriticele
                errors="replace",
                timeout=optiuni.timeout_s,
                cwd=tempfile.gettempdir(),  # departe de CLAUDE.md-ul proiectului
                env=mediu(optiuni),
            )
        except subprocess.TimeoutExpired as exc:
            raise EroareClaude(f"claude -p a depășit {optiuni.timeout_s} s.") from exc
        except OSError as exc:
            raise EroareClaude(f"Nu pot porni claude -p: {exc}") from exc

    return citeste_rezultat(proces, schema)


def citeste_rezultat[T: BaseModel](proces: subprocess.CompletedProcess[str], schema: type[T]) -> T:
    try:
        rezultat = json.loads(proces.stdout)
    except json.JSONDecodeError as exc:
        detalii = (proces.stderr or proces.stdout or "")[:300]
        raise EroareClaude(f"claude -p a ieșit cu codul {proces.returncode}: {detalii}") from exc

    if rezultat.get("is_error") or rezultat.get("subtype") != "success":
        raise EroareClaude(f"claude -p a raportat o eroare: {str(rezultat.get('result'))[:300]}")
    if rezultat.get("structured_output") is None:
        raise EroareClaude(f"claude -p nu a întors structured_output: {str(rezultat.get('result'))[:300]}")
    try:
        obiect = schema.model_validate(rezultat["structured_output"])
    except ValidationError as exc:
        raise EroareClaude(f"Răspuns în afara schemei: {exc}") from exc

    log.info("Răspuns în %s ms (cost echivalent API: %s $)", rezultat.get("duration_ms"), rezultat.get("total_cost_usd"))
    return obiect
