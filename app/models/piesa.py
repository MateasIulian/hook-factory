"""Modelele pentru încărcarea și analiza unei piese."""

from pydantic import BaseModel


class AnalizaAudio(BaseModel):
    durata: float
    bpm: float
    beaturi: list[float]
    pas_energie: float
    energie: list[float]


class PiesaRaspuns(BaseModel):
    piesa_id: str
    titlu: str
    durata_piesa: float
    bpm: float
