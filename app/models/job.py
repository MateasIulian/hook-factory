"""Modelele pentru /genereaza și /clipuri/{job}."""

from typing import Literal

from pydantic import BaseModel

from app.models.control import RaportControl

StareJob = Literal["in_lucru", "gata", "eroare"]
EtapaGenerare = Literal["storyboard", "film"]


class GenereazaCerere(BaseModel):
    idee_id: str
    etapa: EtapaGenerare = "storyboard"
    storyboard_job: str | None = None  # la etapa „film”: jobul de storyboard aprobat


class GenereazaRaspuns(BaseModel):
    job: str
    credite_estimate: int


class JobPublic(BaseModel):
    """Ce vede interfața (CONTRACT.md, ruta 4)."""

    job: str
    idee_id: str
    tip: EtapaGenerare = "storyboard"
    stare: StareJob
    progres: int
    etapa: str
    video: str | None = None
    imagini: list[str] = []  # storyboard: câte o imagine pe cadru, în ordine, pentru aprobare
    cost_credite: int | None = None
    eroare: str | None = None


class JobRaspuns(JobPublic):
    """Răspunsul GET /clipuri/{job}: JobPublic plus URL-urile complete ale fișierelor (v5.8, câmpuri adăugate)."""

    video_url: str | None = None
    imagini_url: list[str] = []


class Job(JobPublic):
    """Starea completă, salvată în output/<job>/job.json."""

    credite_estimate: int
    identificatori: list[str] = []
    planuri_ids: dict[int, str] = {}  # planul (de la 1) → creația Magnific (imaginea la storyboard, video la film)
    storyboard_job: str | None = None  # la film: storyboard-ul aprobat
    pornit_la: float
    durata_s: float | None = None
    control_calitate: RaportControl | None = None  # la film: verdictul pe plan după generare
    planuri_regenerate: list[int] = []  # la film: planurile refăcute după control (cel mult o dată fiecare)
