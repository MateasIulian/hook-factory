"""Modelele montajului: presetul de stil și cadrele de montat."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel

Miscare = Literal["zoom_in", "zoom_out", "pan_stanga", "pan_dreapta", "pan_sus"]


class StilText(BaseModel):
    font: str
    marime: int
    culoare: tuple[int, int, int]
    contur: int
    pozitie_y: float  # centrul textului, ca fracție din înălțime
    durata_fade: float
    ridicare_px: int  # cât urcă textul cât apare


class Preset(BaseModel):
    nume: str
    tranzitie: Literal["fade", "fadeblack", "none"]
    durata_tranzitie: float
    miscari: list[Miscare]
    intensitate_miscare: float  # 0.10 = 10% zoom sau panoramare pe durata cadrului
    grading: str  # lanț de filtre FFmpeg aplicat după tranziții
    fade_video: float
    fade_audio_final: float
    text: StilText


class CadruMontaj(BaseModel):
    imagine: Path
    de_la: float
    pana_la: float
