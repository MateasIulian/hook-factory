import httpx
import pytest

from app.services.talente import site
from app.services.talente.config import SITE_MAX_CARACTERE

HTML = """<html><head><title> VoltUp | Energie </title>
<meta name="description" content="Băutura energizantă pentru tineri.">
<script>var secret = "nu apare";</script><style>p { color: red }</style></head>
<body><nav><p>Acasă</p></nav>
<h1>Energie pentru <b>sesiuni lungi</b></h1><h2>Fără zahăr</h2>
<p>VoltUp e o băutură energizantă făcută pentru studenți, gameri și oameni care se antrenează seara.</p>
</body></html>"""


def test_extrage_titlul_descrierea_titlurile_si_paragrafele() -> None:
    text = site.extrage_text(HTML)
    assert "Titlu: VoltUp | Energie" in text
    assert "Descriere: Băutura energizantă pentru tineri." in text
    assert "Titluri: Energie pentru sesiuni lungi | Fără zahăr" in text
    assert "făcută pentru studenți" in text
    assert "secret" not in text and "color" not in text
    assert "Acasă" not in text  # paragrafele scurte (meniuri) se sar


def test_textul_e_taiat_la_limita() -> None:
    lung = "<p>" + "cuvânt " * 2000 + "</p>"
    assert len(site.extrage_text(lung)) <= SITE_MAX_CARACTERE


@pytest.mark.parametrize("url", ["http://localhost:8000", "http://127.0.0.1/admin", "http://10.0.0.5", "http://"])
def test_adresele_interne_sunt_refuzate(url: str) -> None:
    assert site.citeste_site(url) is None


def test_eroare_de_retea_da_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(site, "adresa_publica", lambda url: True)

    def descarca(url: str) -> str:
        raise httpx.ConnectError("refuzat")

    monkeypatch.setattr(site, "descarca", descarca)
    assert site.citeste_site("voltup.example") is None


def test_site_citit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(site, "adresa_publica", lambda url: True)
    cerute: list[str] = []
    monkeypatch.setattr(site, "descarca", lambda url: cerute.append(url) or HTML)

    assert site.citeste_site("voltup.example").startswith("Titlu: VoltUp")
    assert cerute == ["https://voltup.example"]
