"""Accesul din rețea: cheia pentru rutele care cheltuie credite, URL-urile complete ale fișierelor și CORS."""

import logging
import secrets
from typing import Annotated

from fastapi import Header, HTTPException, Request

from app.config import setari

log = logging.getLogger(__name__)


def cere_cheie(x_api_key: Annotated[str | None, Header()] = None) -> None:
    """Dependință pentru rutele care cheltuie credite: header-ul X-API-Key trebuie să fie HOOK_API_KEY din .env."""
    cheie = setari().hook_api_key
    if not cheie:
        log.error("HOOK_API_KEY lipsește din .env: rutele care cheltuie credite sunt închise.")
        raise HTTPException(503, "Serverul nu are cheia de acces configurată (HOOK_API_KEY).")
    if not x_api_key or not secrets.compare_digest(x_api_key.encode(), cheie.encode()):
        raise HTTPException(401, "Cheie de acces lipsă sau greșită (header-ul X-API-Key).")


def baza_publica(cerere: Request) -> str:
    """Adresa de la care se descarcă fișierele: PUBLIC_BASE_URL din .env sau, dacă lipsește, adresa cererii."""
    return (setari().public_base_url or str(cerere.base_url)).rstrip("/")


def url_complet(baza: str, cale: str) -> str:
    return f"{baza}/{cale.lstrip('/')}"


def origini_cors() -> list[str]:
    """Adresele din CORS_ORIGINS (separate prin virgulă) sau orice adresă, dacă setarea e goală."""
    origini = [o.strip().rstrip("/") for o in setari().cors_origins.split(",") if o.strip()]
    return origini or ["*"]
