"""Punctul de intrare FastAPI: aplicația, CORS, fișierele statice și rutele."""

import logging
import sys

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import clipuri, idei, piesa
from app.config import RADACINA, setari

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

DIR_POTRIVIRE_TALENTE = RADACINA / "Brand Maching"  # modulul potrivire brand ↔ talente stă în folderul lui


def router_potrivire_talente() -> APIRouter:
    """Rutele /talente și /potrivire-talente, din pachetul `potrivire_talente` (folderul „Brand Maching”)."""
    if str(DIR_POTRIVIRE_TALENTE) not in sys.path:
        sys.path.append(str(DIR_POTRIVIRE_TALENTE))
    from potrivire_talente.rute import router

    return router


def creeaza_aplicatia() -> FastAPI:
    s = setari()
    s.dir_piese.mkdir(parents=True, exist_ok=True)
    s.dir_output.mkdir(parents=True, exist_ok=True)

    aplicatie = FastAPI(title="Hook Factory")
    aplicatie.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    aplicatie.mount("/output", StaticFiles(directory=s.dir_output), name="output")
    aplicatie.include_router(piesa.router)
    aplicatie.include_router(idei.router)
    aplicatie.include_router(clipuri.router)
    aplicatie.include_router(router_potrivire_talente())

    @aplicatie.get("/")
    def stare() -> dict[str, str]:
        return {"stare": "ok", "serviciu": "Hook Factory"}

    return aplicatie


app = creeaza_aplicatia()
