"""Citirea site-ului unui brand: titlul, descrierea, h1/h2 și primele paragrafe, cel mult 4.000 de caractere.

Textul site-ului nu se scrie în loguri (doar adresa și lungimea).
"""

import ipaddress
import logging
import socket
import time
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx

from app.services.talente.config import (
    SITE_MAX_CARACTERE,
    SITE_MAX_OCTETI,
    SITE_MIN_PARAGRAF,
    SITE_TIMEOUT_S,
)

log = logging.getLogger(__name__)

ANTET = {"User-Agent": "HookFactory/1.0 (potrivire brand-talente)"}
FARA_TEXT = {"script", "style", "noscript", "svg", "template"}
CU_TEXT = {"title", "h1", "h2", "p"}


class Extractor(HTMLParser):
    """Strânge textul din title, h1, h2 și p, plus meta description; sare peste script și style."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.texte: dict[str, list[str]] = {tag: [] for tag in CU_TEXT}
        self.descriere = ""
        self._tag: str | None = None
        self._bucati: list[str] = []
        self._ascuns = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in FARA_TEXT:
            self._ascuns += 1
        elif tag == "meta":
            self._citeste_meta(dict(attrs))
        elif tag in CU_TEXT and not self._ascuns:
            self._tag, self._bucati = tag, []

    def handle_endtag(self, tag: str) -> None:
        if tag in FARA_TEXT:
            self._ascuns = max(0, self._ascuns - 1)
        elif tag == self._tag:
            if text := " ".join("".join(self._bucati).split()):
                self.texte[tag].append(text)
            self._tag = None

    def handle_data(self, data: str) -> None:
        if self._tag and not self._ascuns:
            self._bucati.append(data)

    def _citeste_meta(self, atribute: dict[str, str | None]) -> None:
        nume = (atribute.get("name") or atribute.get("property") or "").lower()
        if nume in ("description", "og:description") and not self.descriere:
            self.descriere = " ".join((atribute.get("content") or "").split())


def extrage_text(html: str) -> str:
    """Textul util al paginii, cel mult SITE_MAX_CARACTERE."""
    extractor = Extractor()
    extractor.feed(html)
    texte = extractor.texte
    parti = [
        f"Titlu: {texte['title'][0]}" if texte["title"] else "",
        f"Descriere: {extractor.descriere}" if extractor.descriere else "",
        "Titluri: " + " | ".join(texte["h1"] + texte["h2"]) if texte["h1"] or texte["h2"] else "",
        "\n".join(p for p in texte["p"] if len(p) >= SITE_MIN_PARAGRAF),
    ]
    return "\n".join(p for p in parti if p)[:SITE_MAX_CARACTERE].strip()


def cu_schema(url: str) -> str:
    url = url.strip()
    return url if url.startswith(("http://", "https://")) else f"https://{url}"


def adresa_publica(url: str) -> bool:
    """Doar adrese publice: serverul nu citește localhost sau rețeaua internă."""
    gazda = urlparse(url).hostname
    if not gazda:
        return False
    try:
        adrese = {info[4][0] for info in socket.getaddrinfo(gazda, None)}
    except (socket.gaierror, UnicodeError):
        return False
    return bool(adrese) and all(ipaddress.ip_address(a.split("%")[0]).is_global for a in adrese)


def descarca(url: str) -> str:
    """HTML-ul paginii: timeout SITE_TIMEOUT_S, cel mult SITE_MAX_OCTETI."""
    termen = time.monotonic() + SITE_TIMEOUT_S
    with httpx.stream("GET", url, timeout=SITE_TIMEOUT_S, follow_redirects=True, headers=ANTET) as raspuns:
        raspuns.raise_for_status()
        bucati, total = [], 0
        for bucata in raspuns.iter_bytes():
            bucati.append(bucata)
            total += len(bucata)
            if total >= SITE_MAX_OCTETI or time.monotonic() > termen:
                break
        return b"".join(bucati)[:SITE_MAX_OCTETI].decode(raspuns.encoding or "utf-8", errors="replace")


def citeste_site(url: str) -> str | None:
    """Textul util al site-ului sau None dacă nu se poate citi (brandul merge mai departe fără site)."""
    url = cu_schema(url)
    gazda = urlparse(url).hostname
    if not adresa_publica(url):
        log.warning("Site ignorat (adresă invalidă sau nepublică): %s", gazda)
        return None
    try:
        text = extrage_text(descarca(url))
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Nu am putut citi site-ul %s: %s", gazda, type(exc).__name__)
        return None
    log.info("Site citit: %s (%d caractere)", gazda, len(text))
    return text or None
