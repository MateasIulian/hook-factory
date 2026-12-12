"""Modelele pentru /idei: cererea, fragmentul, ideile și ce întoarce Claude."""

from typing import Literal

from pydantic import BaseModel, Field

from app.models.baza import SchemaStricta
from app.models.piesa import Vers

Durata = Literal[20, 40, 60]
Format = Literal["mini_film", "teaser_film", "pov", "dans_tranzitie", "contrast_amuzant"]


class Brand(BaseModel):
    nume: str = Field(min_length=1)
    descriere: str = ""
    poza_url: str | None = None  # rezervat, încă nefolosit


class IdeiCerere(BaseModel):
    piesa_id: str
    durata: Durata
    format: Format
    brand: Brand | None = None


class Fragment(BaseModel):
    start: float
    final: float
    motiv: str
    moment_cheie: float | None = None  # secunde de la începutul clipului: versul-cheie sau saltul de energie
    versuri: list[Vers] = []  # adăugire opțională după v5: versurile din fragment, timpi relativi la clip


class CandidatFragment(BaseModel):
    start: float
    final: float
    energie_medie: float
    moment_cheie: float  # relativ la `start`


class Plan(SchemaStricta):
    """Un plan video de ~5 s: o imagine în storyboard, apoi un singur video."""

    descriere: str  # imaginea de start a planului (storyboard)
    miscare: str  # mișcarea camerei și acțiunea personajului (promptul video)


class Cadru(SchemaStricta):
    """O tăietură din montaj, pe beat: un moment dintr-un plan."""

    de_la: float
    pana_la: float
    plan: int  # numărul planului din `planuri`, de la 1
    vers: str = ""  # adăugire opțională după v5: versul care se aude în tăietură ("" = instrumental)


class TextEcran(SchemaStricta):
    de_la: float
    pana_la: float
    text: str


class IdeeClaude(SchemaStricta):
    """O idee așa cum o scrie Claude (fără ID)."""

    titlu: str
    rezumat: str
    personaj: str
    planuri: list[Plan]
    cadre: list[Cadru]
    text_ecran: list[TextEcran]


class RaspunsClaude(SchemaStricta):
    """Schema răspunsului structurat cerut de la Claude."""

    candidat_ales: int
    motiv_fragment: str
    vers_cheie: str  # versul-cheie al refrenului din fragmentul ales, exact ca în listă ("" dacă e instrumental)
    idei: list[IdeeClaude]


class Idee(IdeeClaude):
    idee_id: str


class IdeiRaspuns(BaseModel):
    piesa_id: str
    durata: int  # la API: 20 | 40 | 60 (validat la cerere); intern se pot face și alte durate
    format: Format
    fragment: Fragment
    idei: list[Idee]


class IdeeSalvata(BaseModel):
    """Tot ce are nevoie /genereaza ca să facă clipul dintr-un singur idee_id."""

    idee: Idee
    piesa_id: str
    durata: int
    format: Format
    fragment: Fragment
    brand: Brand | None = None
