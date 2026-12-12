"""Punctul de intrare FastAPI: aplicația, CORS, fișierele statice și rutele."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import cereri, clipuri, idei, piesa, talente
from app.api.acces import origini_cors
from app.config import setari

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


def creeaza_aplicatia() -> FastAPI:
    s = setari()
    s.dir_piese.mkdir(parents=True, exist_ok=True)
    s.dir_output.mkdir(parents=True, exist_ok=True)

    aplicatie = FastAPI(title="Hook Factory")
    aplicatie.add_middleware(
        CORSMiddleware,
        allow_origins=origini_cors(),  # CORS_ORIGINS din .env; gol = orice adresă
        allow_methods=["*"],
        allow_headers=["*"],
    )
    aplicatie.mount("/output", StaticFiles(directory=s.dir_output), name="output")
    aplicatie.include_router(piesa.router)
    aplicatie.include_router(idei.router)
    aplicatie.include_router(clipuri.router)
    aplicatie.include_router(talente.router)
    aplicatie.include_router(cereri.router)

    @aplicatie.get("/")
    def stare() -> dict[str, str]:
        return {"stare": "ok", "serviciu": "Hook Factory"}

    return aplicatie


app = creeaza_aplicatia()
