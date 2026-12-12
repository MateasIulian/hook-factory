"""Modelele pentru /idei: cererea, fragmentul, ideile și ce întoarce Claude."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Durata = Literal[20, 40, 60]
Stil = Literal["cinematic", "ugc"]


class Brand(BaseModel):
    nume: str = Field(min_length=1)
    descriere: str = ""
    poza_url: str | None = None  # rezervat, încă nefolosit


class IdeiCerere(BaseModel):
    piesa_id: str
    durata: Durata
    stil: Stil
    brand: Brand | None = None


class Fragment(BaseModel):
    start: float
    final: float
    motiv: str


class CandidatFragment(BaseModel):
    start: float
    final: float
    energie_medie: float


class SchemaStricta(BaseModel):
    """Modelele trimise ca schemă către Claude: fără câmpuri în plus (additionalProperties: false)."""

    model_config = ConfigDict(extra="forbid")


class Cadru(SchemaStricta):
    de_la: float
    pana_la: float
    descriere: str


class TextEcran(SchemaStricta):
    de_la: float
    pana_la: float
    text: str


class IdeeClaude(SchemaStricta):
    """O idee așa cum o scrie Claude (fără ID)."""

    titlu: str
    rezumat: str
    personaj: str
    cadre: list[Cadru]
    text_ecran: list[TextEcran]


class RaspunsClaude(SchemaStricta):
    """Schema răspunsului structurat cerut de la Claude."""

    candidat_ales: int
    motiv_fragment: str
    idei: list[IdeeClaude]


class Idee(IdeeClaude):
    idee_id: str


class IdeiRaspuns(BaseModel):
    piesa_id: str
    durata: Durata
    stil: Stil
    fragment: Fragment
    idei: list[Idee]


class IdeeSalvata(BaseModel):
    """Tot ce are nevoie /genereaza ca să facă clipul dintr-un singur idee_id."""

    idee: Idee
    piesa_id: str
    durata: Durata
    stil: Stil
    fragment: Fragment
    brand: Brand | None = None
