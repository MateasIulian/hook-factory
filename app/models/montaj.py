"""Modelele montajului: presetul de stil și cadrele de montat."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel

Miscare = Literal["zoom_in", "zoom_out", "pan_stanga", "pan_dreapta", "pan_sus", "mana"]  # mana = cameră ținută în mână


class StilText(BaseModel):
    font: str
    marime: int
    culoare: tuple[int, int, int]
    contur: int
    pozitie_y: float  # centrul textului, ca fracție din înălțime
    durata_fade: float
    ridicare_px: int  # cât urcă textul cât apare (animația fade_ridicare)
    animatie: Literal["fade_ridicare", "pop"] = "fade_ridicare"
    fundal: tuple[int, int, int, int] | None = None  # cutie RGBA în spatele fiecărui rând (stil TikTok)
    index_font: int = 0  # fața din fișierele .ttc (ex. Avenir Next: 2 = Demi Bold)
    umbra: bool = False  # umbră fină, estompată, în locul conturului
    max_randuri: int | None = None  # dacă textul are mai multe rânduri, fontul se micșorează până încape


class Preset(BaseModel):
    nume: str
    tranzitie: Literal["fade", "fadeblack", "none"]
    durata_tranzitie: float
    miscari: list[Miscare]
    intensitate_miscare: float  # 0.10 = 10% zoom sau panoramare pe durata cadrului
    miscare_lina: bool = False  # True: mișcarea pornește și se oprește lin (smoothstep)
    grading: str  # lanț de filtre FFmpeg aplicat după tranziții
    halation: float = 0.0  # 0 = fără; intensitatea strălucirii calde din jurul luminilor puternice
    grain: int = 0  # 0 = fără; intensitatea grain-ului fin (noise temporal)
    fade_final: float  # singura tranziție lină: imaginea se stinge spre negru la final
    fade_audio_final: float
    text: StilText


class CadruMontaj(BaseModel):
    imagine: Path  # sursa tăieturii: imaginea planului (storyboard); la etapa film, video-ul planului
    de_la: float
    pana_la: float
    inceput_sursa: float = 0.0  # de unde începe tăietura în video-ul planului


class PistaAmbianta(BaseModel):
    """Un fișier de ambianță pus sub muzică: intră la `de_la`, se stinge până la `pana_la`."""

    fisier: Path
    de_la: float
    pana_la: float
    volum: float
    fade_in: float = 0.3
    fade_out: float = 0.8
