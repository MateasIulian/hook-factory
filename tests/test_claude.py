import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from app.config import setari
from app.services import claude
from app.services.claude import EroareClaude, cere_structurat


class Exemplu(BaseModel):
    titlu: str
    numar: int


def rulare_falsa(stdout: str, returncode: int = 0, apeluri: list[dict[str, Any]] | None = None):
    def rulare(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if apeluri is not None:
            sistem = Path(cmd[cmd.index("--system-prompt-file") + 1]).read_text("utf-8")  # fișierul există doar acum
            apeluri.append({"cmd": cmd, "sistem": sistem, **kwargs})
        return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr="eroare stderr")

    return rulare


def rezultat(**campuri: Any) -> str:
    baza = {"type": "result", "subtype": "success", "is_error": False, "structured_output": {"titlu": "t", "numar": 2}}
    return json.dumps(baza | campuri)


@pytest.fixture(autouse=True)
def cli_fals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setari(), "claude_cli", "/cale/claude")


def test_raspuns_valid_si_comanda(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "nu-trebuie-trimisa")
    apeluri: list[dict[str, Any]] = []

    obiect = cere_structurat("sistem", "mesaj lung", Exemplu, rulare=rulare_falsa(rezultat(), apeluri=apeluri))

    assert obiect == Exemplu(titlu="t", numar=2)
    apel = apeluri[0]
    cmd = apel["cmd"]
    assert cmd[:2] == ["/cale/claude", "-p"]
    assert cmd[cmd.index("--model") + 1] == "claude-sonnet-5-5"
    assert cmd[cmd.index("--tools") + 1] == ""
    assert json.loads(cmd[cmd.index("--json-schema") + 1])["required"] == ["titlu", "numar"]
    assert cmd[cmd.index("--json-schema") + 1].isascii()  # sigur și prin cmd.exe, pe Windows
    assert "--system-prompt" not in cmd and apel["sistem"] == "sistem"  # promptul vine din fișier
    assert apel["input"] == "mesaj lung" and apel["encoding"] == "utf-8"
    assert "ANTHROPIC_API_KEY" not in apel["env"]


@pytest.mark.parametrize(
    "stdout",
    [
        "nu e json",
        rezultat(is_error=True, result="limită atinsă"),
        rezultat(subtype="error_max_turns"),
        rezultat(structured_output=None),
        rezultat(structured_output={"titlu": "t"}),
    ],
)
def test_raspunsuri_invalide(stdout: str) -> None:
    with pytest.raises(EroareClaude):
        cere_structurat("s", "m", Exemplu, rulare=rulare_falsa(stdout, returncode=1))


def test_timeout() -> None:
    def rulare(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd, 1)

    with pytest.raises(EroareClaude, match="depășit"):
        cere_structurat("s", "m", Exemplu, rulare=rulare)


def test_cli_negasit(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr(setari(), "claude_cli", "")
    monkeypatch.setattr(claude.shutil, "which", lambda _: None)
    monkeypatch.setattr(claude.Path, "home", lambda: tmp_path)

    with pytest.raises(EroareClaude, match="CLAUDE_CLI_PATH"):
        claude.gaseste_cli()


def test_cli_din_env_si_din_locurile_obisnuite(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from app.config import Setari

    monkeypatch.setenv("CLAUDE_CLI_PATH", "C:/Users/coleg/.local/bin/claude.exe")
    assert Setari(_env_file=None).claude_cli == "C:/Users/coleg/.local/bin/claude.exe"

    monkeypatch.setattr(setari(), "claude_cli", "")
    monkeypatch.setattr(claude.shutil, "which", lambda _: None)
    monkeypatch.setattr(claude.Path, "home", lambda: tmp_path)
    nativ = tmp_path / ".local" / "bin" / "claude"
    nativ.parent.mkdir(parents=True)
    nativ.write_text("")
    assert claude.gaseste_cli() == str(nativ)
