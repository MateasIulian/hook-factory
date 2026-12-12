"""Fixture-uri comune: Claude fals (fără apeluri reale), cache gol, site necitit."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from app.services.claude import EroareClaude
from app.services.talente import explicatii, profil_brand, stocare_cereri

PROFIL_VALID: dict[str, Any] = {
    "valori": ["autenticitate", "creativitate", "distractie"],
    "ton": ["energic", "amuzant"],
    "interese_public": ["hip-hop", "trenduri TikTok"],
    "categorii_relevante": ["clipuri_scurte", "videoclipuri_muzicale"],
    "categorie_produs": "bauturi_energizante",
    "teme_evitate": [],
    "rezumat": "Băutură energizantă pentru tineri activi.",
}

Raspuns = dict[str, Any] | Exception | Callable[[str], dict[str, Any]]


@dataclass
class ClaudeFals:
    """Înlocuiește `cere_structurat`: dă pe rând răspunsurile primite (dict, excepție sau funcție de mesaj)."""

    raspunsuri: list[Raspuns] = field(default_factory=list)
    apeluri: list[dict[str, Any]] = field(default_factory=list)

    def __call__(self, sistem: str, mesaj: str, schema: type, optiuni: Any = None) -> Any:
        self.apeluri.append({"sistem": sistem, "mesaj": mesaj, "schema": schema, "optiuni": optiuni})
        if not self.raspunsuri:
            raise EroareClaude("fără răspuns în test")
        raspuns = self.raspunsuri.pop(0)
        if isinstance(raspuns, Exception):
            raise raspuns
        date = raspuns(mesaj) if callable(raspuns) else raspuns
        return schema.model_validate(date)


def explicatii_pentru_toti(mesaj: str) -> dict[str, Any]:
    """Un răspuns valid pentru toate talentele din mesaj (ID-urile se citesc din JSON-ul trimis)."""
    ids = dict.fromkeys(re.findall(r'"talent_id": "([^"]+)"', mesaj))
    concept = {"idee": "idee", "format": "Reel de 30 s", "platforma": "instagram", "livrabile": ["1 Reel", "3 Stories"]}
    return {"explicatii": [{"talent_id": i, "motiv": f"Motiv pentru {i}.", "concept_campanie": concept} for i in ids]}


@pytest.fixture(autouse=True)
def cache_gol(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Fiecare test pornește cu cache-urile goale, în fișiere temporare (nu în data/); întoarce cel de profiluri."""
    monkeypatch.setattr(explicatii.CACHE, "cale", tmp_path / "cache_explicatii.json")
    cale = tmp_path / "cache_profiluri.json"
    monkeypatch.setattr(profil_brand.CACHE, "cale", cale)
    return cale


@pytest.fixture(autouse=True)
def fara_site(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(profil_brand, "citeste_site", lambda url: None)


@pytest.fixture
def claude_profil(monkeypatch: pytest.MonkeyPatch) -> ClaudeFals:
    fals = ClaudeFals()
    monkeypatch.setattr(profil_brand, "cere_structurat", fals)
    return fals


@pytest.fixture
def claude_explicatii(monkeypatch: pytest.MonkeyPatch) -> ClaudeFals:
    fals = ClaudeFals()
    monkeypatch.setattr(explicatii, "cere_structurat", fals)
    return fals


@pytest.fixture(autouse=True)
def cereri_temporare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Niciun test nu scrie în data/cereri.json."""
    cale = tmp_path / "cereri.json"
    monkeypatch.setattr(stocare_cereri, "CALE_CERERI", cale)
    return cale


@pytest.fixture
def claude_ok(claude_profil: ClaudeFals, claude_explicatii: ClaudeFals) -> tuple[ClaudeFals, ClaudeFals]:
    """Claude fals care răspunde corect o dată la profil și o dată la explicații."""
    claude_profil.raspunsuri = [PROFIL_VALID]
    claude_explicatii.raspunsuri = [explicatii_pentru_toti]
    return claude_profil, claude_explicatii
