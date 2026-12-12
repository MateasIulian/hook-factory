"""Apelul către Claude cu răspuns structurat, după schema JSON a unui model Pydantic.

Două moduri:
- implicit, Claude Code non-interactiv (`claude -p`), pe abonament: schema merge în `--json-schema`,
  iar obiectul validat vine în câmpul `structured_output`;
- cu `ANTHROPIC_API_KEY` în `.env` (ex. serverul fără Claude Code): SDK-ul Anthropic (`messages.parse`),
  același model, effort, schemă și timeout. Doar apelurile fără tool-uri, MCP sau foldere trec pe API;
  Magnific (MCP) și controlul de calitate (citește cadre cu Read) rămân pe `claude -p`.
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from app.config import setari

log = logging.getLogger(__name__)

MAX_TOKENS_API = 32000  # gândirea adaptivă + JSON-ul răspunsului; fără streaming, cu timeout explicit
BETA_FALLBACK = "server-side-fallback-2026-07-01"
# Aliasurile lui `claude -p` (`--model sonnet`); API-ul cere ID-ul complet al modelului.
ALIASURI_CLI = {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5", "haiku": "claude-haiku-5-5"}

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
    """Trimite `mesaj` și întoarce răspunsul validat după `schema`: prin API dacă există cheie, altfel prin `claude -p`."""
    optiuni = optiuni or optiuni_idei()
    if prin_api(optiuni):
        return cere_prin_api(sistem, mesaj, schema, optiuni)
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


# --- Modul cu cheie API (SDK-ul Anthropic) ---


def cheie_api() -> str:
    """ANTHROPIC_API_KEY din .env; gol = toate apelurile merg prin `claude -p`, pe abonament."""
    return setari().anthropic_api_key.get_secret_value()


def prin_api(optiuni: Optiuni) -> bool:
    """Apelul merge prin API doar dacă există cheie și nu cere tool-uri, MCP, hook-uri sau foldere (Claude Code)."""
    cu_unelte = optiuni.tools or optiuni.permise or optiuni.mcp or optiuni.setari_json or optiuni.directoare
    return bool(cheie_api()) and not cu_unelte


@lru_cache(maxsize=1)
def client_api(cheie: str) -> anthropic.Anthropic:
    """Clientul SDK, fără reîncercări: timpul total al apelului rămâne timeout-ul lui, ca la `claude -p`
    (potrivirea talentelor își taie timeout-ul la timpul rămas din cerere)."""
    return anthropic.Anthropic(api_key=cheie, max_retries=0)


def fara_cheie(text: str) -> str:
    """Textul unei erori, fără cheia API (dacă ar apărea vreodată în el)."""
    cheie = cheie_api()
    return text.replace(cheie, "***") if cheie else text


def model_api(model: str) -> str:
    """ID-ul complet trimis la API: aliasurile CLI se traduc explicit, ID-urile `claude-…` rămân neschimbate."""
    if model in ALIASURI_CLI:
        return ALIASURI_CLI[model]
    if model.startswith("claude-"):
        return model
    raise EroareClaude(f"Modelul „{model}” nu e un ID de model pentru API (ex. claude-sonnet-5-5).")


def parametri_api(sistem: str, mesaj: str, schema: type[BaseModel], optiuni: Optiuni) -> dict[str, Any]:
    """Cererea `beta.messages.parse`: același model, effort, schemă și timeout ca apelul prin `claude -p`."""
    parametri: dict[str, Any] = {
        "model": model_api(optiuni.model),
        "max_tokens": MAX_TOKENS_API,
        "system": sistem,
        "messages": [{"role": "user", "content": mesaj}],
        "output_config": {"effort": optiuni.effort},
        "output_format": schema,
        "timeout": optiuni.timeout_s,
    }
    if setari().anthropic_fallbacks:  # oprit implicit; la refuz, API-ul reia cererea pe un model de rezervă
        parametri |= {"betas": [BETA_FALLBACK], "fallbacks": "default"}
    return parametri


def cere_prin_api[T: BaseModel](sistem: str, mesaj: str, schema: type[T], optiuni: Optiuni) -> T:
    log.info("API Anthropic (%s, %s) → %s", optiuni.model, optiuni.effort, schema.__name__)
    try:
        raspuns = client_api(cheie_api()).beta.messages.parse(**parametri_api(sistem, mesaj, schema, optiuni))
    except anthropic.APITimeoutError as exc:
        raise EroareClaude(f"API-ul Anthropic a depășit {optiuni.timeout_s} s.") from exc
    except anthropic.AuthenticationError as exc:
        raise EroareClaude("API-ul Anthropic a refuzat cheia (ANTHROPIC_API_KEY din .env).") from exc
    except anthropic.APIStatusError as exc:
        raise EroareClaude(f"API-ul Anthropic a răspuns {exc.status_code}: {fara_cheie(exc.message)[:300]}") from exc
    except anthropic.APIConnectionError as exc:
        raise EroareClaude("Nu mă pot conecta la API-ul Anthropic.") from exc
    except ValidationError as exc:
        raise EroareClaude(f"Răspuns API în afara schemei (sau tăiat): {fara_cheie(str(exc))[:300]}") from exc

    if raspuns.stop_reason == "refusal":
        categorie = raspuns.stop_details.category if raspuns.stop_details else None
        raise EroareClaude(f"Claude a refuzat cererea (categoria: {categorie}).")
    if raspuns.stop_reason == "max_tokens":
        raise EroareClaude(f"Răspunsul API a fost tăiat la {MAX_TOKENS_API} de tokeni.")
    if (obiect := raspuns.parsed_output) is None:
        raise EroareClaude("API-ul Anthropic nu a întors un răspuns structurat.")

    log.info("Răspuns API (%s): %s tokeni la intrare, %s la ieșire",
             raspuns.model, raspuns.usage.input_tokens, raspuns.usage.output_tokens)
    return obiect
