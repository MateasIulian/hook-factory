"""Modelele pentru încărcarea și analiza unei piese."""

from pydantic import BaseModel


class Vers(BaseModel):
    """Un vers cântat, cu timpii lui în piesă (secunde)."""

    de_la: float
    pana_la: float
    text: str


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
