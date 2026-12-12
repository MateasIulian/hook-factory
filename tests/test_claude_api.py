"""Modul cu cheie API: cere_structurat prin SDK-ul Anthropic, cu API-ul simulat (transport HTTP fals)."""

import json
import logging
import subprocess

import anthropic
import httpx2
import pytest
from pydantic import BaseModel, SecretStr

from app.config import Setari, setari
from app.services import claude
from app.services.claude import EroareClaude, Optiuni, cere_structurat

CHEIE = "sk-ant-test-cheie-secreta-123"


class Raspuns(BaseModel):
    titlu: str
    scor: int


def mesaj_api(text: str, stop_reason: str = "end_turn", **extra) -> dict:
    return {
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
        "content": [{"type": "text", "text": text}] if text else [],
        "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 7}, **extra,
    }


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    """Cheia setată și un client SDK real, cu răspunsurile date de `raspunsuri` (și cererile păstrate)."""
    cereri: list[httpx2.Request] = []
    raspunsuri: list = []

    def handler(cerere: httpx2.Request) -> httpx2.Response:
        cereri.append(cerere)
        raspuns = raspunsuri.pop(0)
        if isinstance(raspuns, Exception):
            raise raspuns
        return raspuns

    client = anthropic.Anthropic(
        api_key=CHEIE, max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))
    )
    monkeypatch.setattr(setari(), "anthropic_api_key", SecretStr(CHEIE))
    monkeypatch.setattr(claude, "client_api", lambda cheie: client)
    return cereri, raspunsuri


def fara_subprocess(*args, **kwargs):
    raise AssertionError("cu cheie API nu se pornește claude -p")


def test_cu_cheie_merge_prin_api_cu_acelasi_model_schema_si_timeout(api) -> None:
    cereri, raspunsuri = api
    raspunsuri.append(httpx2.Response(200, json=mesaj_api('{"titlu": "Gata", "scor": 4}')))
    optiuni = Optiuni(model="claude-sonnet-5-5", effort="low", timeout_s=37)

    rezultat = cere_structurat("Ești un test.", "Dă-mi un titlu.", Raspuns, optiuni, rulare=fara_subprocess)

    assert rezultat == Raspuns(titlu="Gata", scor=4)
    cerere = cereri[0]
    corp = json.loads(cerere.content)
    assert CHEIE in cerere.headers["authorization"]
    assert corp["model"] == "claude-sonnet-5-5"
    assert corp["system"] == "Ești un test."
    assert corp["messages"] == [{"role": "user", "content": "Dă-mi un titlu."}]
    assert corp["output_config"]["effort"] == "low"
    assert corp["output_config"]["format"]["type"] == "json_schema"
    assert set(corp["output_config"]["format"]["schema"]["properties"]) == {"titlu", "scor"}
    assert cerere.extensions["timeout"]["read"] == 37  # același timeout ca la claude -p
    assert "fallbacks" not in corp  # oprit implicit
    assert claude.BETA_FALLBACK not in cerere.headers.get("anthropic-beta", "")


def test_fallback_e_oprit_implicit_si_se_poate_porni(api, monkeypatch: pytest.MonkeyPatch) -> None:
    assert Setari.model_fields["anthropic_fallbacks"].default is False  # lipsește din .env = oprit
    cereri, raspunsuri = api
    monkeypatch.setattr(setari(), "anthropic_fallbacks", True)
    raspunsuri.append(httpx2.Response(200, json=mesaj_api('{"titlu": "x", "scor": 1}')))
    cere_structurat("s", "m", Raspuns, Optiuni(model="claude-sonnet-5-5", effort="low"), rulare=fara_subprocess)
    assert json.loads(cereri[0].content)["fallbacks"] == "default"
    assert claude.BETA_FALLBACK in cereri[0].headers["anthropic-beta"]


@pytest.mark.parametrize(
    ("model", "id_api"),
    [
        ("sonnet", "claude-sonnet-5-5"),
        ("opus", "claude-opus-5-5"),
        ("haiku", "claude-haiku-5-5"),
        ("claude-sonnet-5-5", "claude-sonnet-5-5"),
        ("claude-opus-5-5", "claude-opus-5-5"),
    ],
)
def test_aliasurile_cli_devin_id_uri_complete(model: str, id_api: str) -> None:
    assert claude.model_api(model) == id_api


def test_model_necunoscut_e_refuzat_inainte_de_api() -> None:
    with pytest.raises(EroareClaude, match="ID de model"):
        claude.model_api("sonet")


def test_modelele_configurate_sunt_id_uri_complete() -> None:
    from app.services.talente.config import MODEL_CLAUDE

    s = Setari.model_fields
    for model in (s["model_idei"].default, s["model_control"].default, s["model_agent_magnific"].default, MODEL_CLAUDE):
        assert model.startswith("claude-") and claude.model_api(model) == model


def test_alias_din_env_ajunge_la_api_ca_id_complet(api) -> None:
    cereri, raspunsuri = api
    raspunsuri.append(httpx2.Response(200, json=mesaj_api('{"titlu": "x", "scor": 1}')))
    cere_structurat("s", "m", Raspuns, Optiuni(model="sonnet", effort="low"), rulare=fara_subprocess)
    assert json.loads(cereri[0].content)["model"] == "claude-sonnet-5-5"


def raspuns_claude_p() -> subprocess.CompletedProcess[str]:
    iesire = {"subtype": "success", "is_error": False, "structured_output": {"titlu": "CLI", "scor": 2}}
    return subprocess.CompletedProcess([], 0, json.dumps(iesire), "")


def test_fara_cheie_ramane_claude_p(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(claude, "client_api", lambda cheie: pytest.fail("fără cheie nu se folosește API-ul"))
    monkeypatch.setattr(claude, "gaseste_cli", lambda: "claude")
    rezultat = cere_structurat("s", "m", Raspuns, Optiuni(model="m", effort="low"), rulare=lambda *a, **k: raspuns_claude_p())
    assert rezultat.titlu == "CLI"


@pytest.mark.parametrize(
    "optiuni",
    [
        Optiuni(model="m", effort="low", mcp=True, permise=["mcp__magnific__x"]),  # Magnific
        Optiuni(model="m", effort="high", tools="Read", permise=["Read"], directoare=["/tmp"]),  # controlul cadrelor
    ],
)
def test_apelurile_cu_unelte_raman_pe_claude_p(api, monkeypatch: pytest.MonkeyPatch, optiuni: Optiuni) -> None:
    cereri, _ = api
    monkeypatch.setattr(claude, "gaseste_cli", lambda: "claude")
    rezultat = cere_structurat("s", "m", Raspuns, optiuni, rulare=lambda *a, **k: raspuns_claude_p())
    assert rezultat.titlu == "CLI" and cereri == []


@pytest.mark.parametrize(
    ("raspuns", "eroare"),
    [
        (httpx2.ReadTimeout("lent"), "depășit 30 s"),
        (httpx2.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}), "refuzat cheia"),
        (httpx2.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}), "529"),
        (httpx2.Response(200, json=mesaj_api("", "refusal", stop_details={"type": "refusal", "category": "cyber", "explanation": "x"})), "refuzat cererea"),
        (httpx2.Response(200, json=mesaj_api('{"titlu": "neter', "max_tokens")), "tăiat"),
        (httpx2.Response(200, json=mesaj_api('{"titlu": "x", "scor": "mult"}')), "schemei"),
    ],
)
def test_erorile_api_devin_eroare_claude(api, raspuns, eroare: str) -> None:
    _, raspunsuri = api
    raspunsuri.append(raspuns)
    with pytest.raises(EroareClaude, match=eroare):
        cere_structurat("s", "m", Raspuns, Optiuni(model="claude-sonnet-5-5", effort="low", timeout_s=30), rulare=fara_subprocess)


def test_cheia_nu_apare_in_loguri_si_erori(api, caplog: pytest.LogCaptureFixture) -> None:
    _, raspunsuri = api
    raspunsuri += [
        httpx2.Response(200, json=mesaj_api('{"titlu": "ok", "scor": 3}')),
        httpx2.Response(400, json={"type": "error", "error": {"type": "invalid_request_error", "message": f"ecou {CHEIE}"}}),
    ]
    optiuni = Optiuni(model="claude-sonnet-5-5", effort="low")
    with caplog.at_level(logging.DEBUG):
        cere_structurat("s", "m", Raspuns, optiuni, rulare=fara_subprocess)
        with pytest.raises(EroareClaude) as eroare:
            cere_structurat("s", "m", Raspuns, optiuni, rulare=fara_subprocess)

    assert CHEIE not in caplog.text
    assert CHEIE not in str(eroare.value) and "***" in str(eroare.value)
    assert CHEIE not in repr(setari()) and CHEIE not in str(setari().model_dump())
