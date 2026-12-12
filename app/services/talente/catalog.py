"""Catalogul de talente GTU (data/talente.json): încărcat și validat o singură dată."""

import logging
from functools import lru_cache
from pathlib import Path

from app.config import RADACINA
from app.models.talente import (
    Catalog,
    CatalogPublic,
    PlatformaPublica,
    Talent,
    TalentPublic,
    ValoareEstimata,
)

log = logging.getLogger(__name__)

CALE_CATALOG = RADACINA / "data" / "talente.json"


def incarca(cale: Path) -> Catalog:
    return Catalog.model_validate_json(cale.read_text("utf-8"))


@lru_cache
def catalog() -> Catalog:
    incarcat = incarca(CALE_CATALOG)
    log.info("Catalog de talente: %d talente", len(incarcat.talente))
    return incarcat


def talent(talent_id: str) -> Talent | None:
    return next((t for t in catalog().talente if t.id == talent_id), None)


def sursa_platformei_principale(talent: Talent) -> str | None:
    urmaritori = talent.urmaritori.get(talent.platforma_principala.platforma)
    return urmaritori.sursa if urmaritori else None


def talent_public(talent: Talent) -> TalentPublic:
    principala = talent.platforma_principala
    return TalentPublic(
        id=talent.id,
        nume=talent.nume,
        tip=talent.tip,
        nivel=talent.nivel,
        platforma_principala=PlatformaPublica(
            platforma=principala.platforma,
            urmaritori=principala.urmaritori,
            sursa=sursa_platformei_principale(talent),
        ),
        valori=[ValoareEstimata(valoare=v.valoare) for v in talent.valori],
        categorii=talent.categorii_gtu,
        tip_continut=talent.tip_continut,
    )


def catalog_public() -> CatalogPublic:
    """Ce vede interfața: fără `_meta`, linkuri sau note interne."""
    return CatalogPublic(talente=[talent_public(t) for t in catalog().talente])
