import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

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

    assert fara == {
        "prompt": "un prompt", "mode": setari().model_imagine, "aspectRatio": "9:16", "count": 1, "resolution": "2k"
    }
    assert cu["references"] == [{"type": "image", "identifier": "c_123"}]
    assert '"aspectRatio": "9:16"' in magnific.instructiuni_generare(cu)


def test_genereaza_imagine_descarca_cu_extensia_reala(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    apeluri: list[Any] = []
    monkeypatch.setattr(
        magnific,
        "cere_structurat",
        lambda *a: apeluri.append(a) or magnific.ImagineMagnific(identifier="c_1", url="https://x/y", eroare=""),
    )

    def descarca(url: str, destinatie: Path) -> Path:
        Image.new("RGB", (4, 4)).save(destinatie, format="JPEG")
        return destinatie

    monkeypatch.setattr(magnific, "descarca", descarca)

    identificator, cale = magnific.genereaza_imagine("prompt", tmp_path / "cadru_01", referinta="c_0")

    assert identificator == "c_1"
    assert cale == tmp_path / "cadru_01.jpg" and cale.is_file()
    assert not list(tmp_path.glob("*.descarcare"))  # fișierul temporar a fost redenumit
    assert "c_0" in apeluri[0][1]


def test_rezolutia_se_trimite_doar_cand_e_setata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setari(), "rezolutie_imagine", None)
    assert "resolution" not in magnific.parametri_generare("p", None)


def test_fisier_descarcat_invalid(tmp_path: Path) -> None:
    fals = tmp_path / "x.descarcare"
    fals.write_text("nu e imagine")
    with pytest.raises(magnific.EroareMagnific):
        magnific.cu_extensie_reala(fals)


@pytest.mark.parametrize(("eroare", "url"), [("credite insuficiente", ""), ("", "nu-e-url")])
def test_genereaza_imagine_esuata(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, eroare: str, url: str) -> None:
    monkeypatch.setattr(
        magnific, "cere_structurat", lambda *a: magnific.ImagineMagnific(identifier="c_1", url=url, eroare=eroare)
    )
    with pytest.raises(magnific.EroareMagnific):
        magnific.genereaza_imagine("prompt", tmp_path / "a.png")
