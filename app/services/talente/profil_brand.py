"""Profilul brandului: site-ul (opțional) + un apel `claude -p`, cu un retry și profil de rezervă.

Profilurile reușite stau în cache-ul persistent data/cache_profiluri.json, după datele care ajung la Claude
(nume, site, produs, public țintă): bugetul, platformele și valorile confirmate nu schimbă profilul.
`reimprospateaza=True` ocolește cache-ul și îl suprascrie cu profilul nou.
"""

import hashlib
import logging

from app.config import RADACINA
from app.models.talente import BrandInput, ProfilBrand, ProfilClaude
from app.services.claude import EroareClaude, cere_structurat
from app.services.talente import vocabular
from app.services.talente.apel_claude import Termen, optiuni
from app.services.talente.cache_json import CacheJson
from app.services.talente.config import BUGET_TOTAL_S, CATEGORIE_NESPECIFICA
from app.services.talente.prompturi import SISTEM_PROFIL, mesaj_corectie, mesaj_profil
from app.services.talente.site import citeste_site
from app.services.talente.text import contine

log = logging.getLogger(__name__)

INCERCARI = 2  # primul apel + un retry cu eroarea
CAMPURI_CACHE = {"nume", "site", "produs", "public_tinta"}
CACHE: CacheJson[ProfilBrand] = CacheJson(RADACINA / "data" / "cache_profiluri.json", ProfilBrand)

def profileaza(brand: BrandInput, termen: Termen | None = None, reimprospateaza: bool = False) -> ProfilBrand:
    """Profilul brandului; `valori_confirmate`, dacă există, înlocuiesc valorile propuse."""
    cheie = cheie_cache(brand)
    profil = None if reimprospateaza else CACHE.citeste(cheie)
    if profil is None:
        profil = profil_nou(brand, termen or Termen(BUGET_TOTAL_S))
        if profil.generat_de == "claude":  # fallback-ul nu intră în cache
            CACHE.salveaza(cheie, profil)
    else:
        log.info("Profil din cache pentru %s", brand.nume)
    return cu_valori_confirmate(profil, brand.valori_confirmate)


def cheie_cache(brand: BrandInput) -> str:
    return hashlib.sha256(brand.model_dump_json(include=CAMPURI_CACHE).encode()).hexdigest()


def profil_nou(brand: BrandInput, termen: Termen) -> ProfilBrand:
    text_site = citeste_site(brand.site) if brand.site else None
    raspuns = cere_profil(mesaj_profil(brand, text_site), termen)
    if raspuns is None:
        log.warning("Profil de rezervă pentru %s", brand.nume)
        return profil_rezerva(brand, site_citit=text_site is not None)
    return ProfilBrand(**raspuns.model_dump(), generat_de="claude", site_citit=text_site is not None)


def cere_profil(mesaj: str, termen: Termen) -> ProfilClaude | None:
    """Un apel și, dacă răspunsul e respins, un singur retry cu eroarea; None dacă pică sau nu mai e timp."""
    eroare: str | None = None
    for incercare in range(1, INCERCARI + 1):
        if (optiuni_apel := optiuni(termen)) is None:
            log.warning("Nu mai e timp pentru profilul brandului (încercarea %d)", incercare)
            return None
        text = mesaj if eroare is None else mesaj_corectie(mesaj, eroare)
        try:
            return cere_structurat(SISTEM_PROFIL, text, ProfilClaude, optiuni_apel)
        except EroareClaude as exc:
            eroare = str(exc)
            log.warning("Profil respins (încercarea %d): %s", incercare, eroare[:300])
    return None


def profil_rezerva(brand: BrandInput, site_citit: bool) -> ProfilBrand:
    """Fără Claude: categoria „altele”, fără valori; interesele și categoriile găsite în textul brandului."""
    public = brand.public_tinta
    text = " ".join(filter(None, [brand.produs, public.descriere if public else None]))
    return ProfilBrand(
        valori=[],
        ton=[],
        interese_public=[i for i in vocabular.interese() if contine(text, i)],
        categorii_relevante=[c for c in vocabular.categorii_nisa() if contine(text, c)],
        categorie_produs=CATEGORIE_NESPECIFICA,
        teme_evitate=[],
        rezumat=f"Profil de rezervă, fără AI: {brand.nume}, {brand.produs}.",
        generat_de="fallback",
        site_citit=site_citit,
    )


def cu_valori_confirmate(profil: ProfilBrand, valori: list[str] | None) -> ProfilBrand:
    return profil.model_copy(update={"valori": list(valori)}) if valori else profil
