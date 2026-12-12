"""Ruta POST /idei: alege fragmentul și propune 3 idei de poveste."""

import logging

from fastapi import APIRouter, HTTPException

from app.models.idei import IdeiCerere, IdeiRaspuns
from app.services.claude import EroareClaude
from app.services.fragment import FragmentImposibil
from app.services.idei import propune_idei
from app.services.stocare import PiesaInexistenta

log = logging.getLogger(__name__)

router = APIRouter()


@router.post("/idei", response_model=IdeiRaspuns)
def idei(cerere: IdeiCerere) -> IdeiRaspuns:
    try:
        return propune_idei(cerere)
    except PiesaInexistenta as exc:
        raise HTTPException(404, f"Piesa {cerere.piesa_id} nu există.") from exc
    except FragmentImposibil as exc:
        raise HTTPException(400, str(exc)) from exc
    except EroareClaude as exc:
        log.error("Idei eșuate pentru %s: %s", cerere.piesa_id, exc)
        raise HTTPException(502, "Nu am putut genera ideile. Încearcă din nou.") from exc
