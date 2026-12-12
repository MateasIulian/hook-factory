import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from app.config import setari
from app.hooks.o_singura_generare import verifica
from app.services import magnific
from app.services.claude import comanda, mediu


def test_hookul_permite_o_singura_generare(tmp_path: Path) -> None:
    marcaj = str(tmp_path / "generat")

    primul = verifica(marcaj)["hookSpecificOutput"]
    al_doilea = verifica(marcaj)["hookSpecificOutput"]

    assert primul["permissionDecision"] == "allow"
    assert al_doilea["permissionDecision"] == "deny"


def test_hookul_ruleaza_ca_proces(tmp_path: Path) -> None:
    hook = json.loads(magnific.setari_hook())["hooks"]["PreToolUse"][0]
    assert hook["matcher"] == magnific.GENERARE

    rezultate = [
        json.loads(subprocess.run(hook["hooks"][0]["command"], shell=True, input="{}", capture_output=True, text=True).stdout)
        for _ in range(2)
    ]
    assert [r["hookSpecificOutput"]["permissionDecision"] for r in rezultate] == ["allow", "deny"]


def test_optiunile_de_generare_sunt_restranse() -> None:
    optiuni = magnific.optiuni(["images_generate", "creations_get"], cu_hook=True, timeout_s=60)
    cmd = comanda("/claude", "sistem", magnific.ImagineMagnific, optiuni)

    assert "--strict-mcp-config" not in cmd  # connectorii claude.ai trebuie încărcați
    permise = cmd[cmd.index("--allowedTools") + 1 : cmd.index("--setting-sources")]
    assert permise == ["ToolSearch", magnific.GENERARE, f"{magnific.PREFIX}creations_get"]
    assert json.loads(cmd[cmd.index("--settings") + 1])["hooks"]["PreToolUse"][0]["matcher"] == magnific.GENERARE
    assert mediu(optiuni)["MCP_CONNECTION_NONBLOCKING"] == "0"


def test_parametri_generare() -> None:
    fara = magnific.parametri_generare("un prompt", None)
    cu = magnific.parametri_generare("un prompt", "c_123")

    assert fara == {"prompt": "un prompt", "mode": setari().model_imagine, "aspectRatio": "9:16", "count": 1}
    assert cu["references"] == [{"type": "image", "identifier": "c_123"}]
    assert '"aspectRatio": "9:16"' in magnific.instructiuni_generare(cu)


def test_genereaza_imagine_descarca(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    apeluri: list[Any] = []
    monkeypatch.setattr(
        magnific,
        "cere_structurat",
        lambda *a: apeluri.append(a) or magnific.ImagineMagnific(identifier="c_1", url="https://x/y.png", eroare=""),
    )
    monkeypatch.setattr(magnific, "descarca", lambda url, dest: dest.write_bytes(b"png"))

    identificator = magnific.genereaza_imagine("prompt", tmp_path / "a.png", referinta="c_0")

    assert identificator == "c_1"
    assert (tmp_path / "a.png").read_bytes() == b"png"
    assert "c_0" in apeluri[0][1]


@pytest.mark.parametrize(("eroare", "url"), [("credite insuficiente", ""), ("", "nu-e-url")])
def test_genereaza_imagine_esuata(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, eroare: str, url: str) -> None:
    monkeypatch.setattr(
        magnific, "cere_structurat", lambda *a: magnific.ImagineMagnific(identifier="c_1", url=url, eroare=eroare)
    )
    with pytest.raises(magnific.EroareMagnific):
        magnific.genereaza_imagine("prompt", tmp_path / "a.png")
