"""Modelele panoului agenției GTU (v5.3): cererile trimise de branduri pentru un talent, statusul și statisticile.

GDPR: în afară de datele brandului și ale talentului se salvează doar `contact_email`, opțional.
"""

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.baza import SchemaStricta
from app.models.talente import (
    BrandInput,
    ConceptCampanie,
    Nivel,
    PlajaPret,
    Reach,
    Recomandare,
    Risc,
)

StatusCerere = Literal["noua", "in_discutie", "aprobata", "respinsa"]


class BrandCerere(BrandInput):
    contact_email: str | None = Field(default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CopieRecomandare(SchemaStricta):
    """Recomandarea din momentul trimiterii (nu se recalculează) și rezumatul profilului brandului."""

    scor: int
    concept_campanie: ConceptCampanie
    reach: Reach | None
    plaja_pret: PlajaPret
    riscuri: list[Risc]
    rezumat_profil: str | None


class SchimbareStatus(SchemaStricta):
    status: StatusCerere
    ora: datetime


class Cerere(SchemaStricta):
    id: str  # „c_…”
    creat_la: datetime
    brand: BrandCerere
    talent_id: str
    talent_nume: str
    recomandare: CopieRecomandare | None
    status: StatusCerere
    pret_final_eur: float | None = None  # prețul final pe livrabil (aceeași unitate ca plaja de preț)
    talent_alternativ_id: str | None = None
    talent_alternativ_nume: str | None = None
    nota_agentie: str | None = None
    istoric: list[SchimbareStatus]


class CerereNoua(SchemaStricta):
    """POST /cereri: brandul cere un talent, de obicei cu recomandarea primită de la /potrivire-talente."""

    brand: BrandCerere
    talent_id: str
    recomandare: Recomandare | None = None  # recomandarea întreagă, așa cum a venit de la /potrivire-talente
    rezumat_profil: str | None = Field(default=None, max_length=1000)


class ActualizareCerere(SchemaStricta):
    """PATCH /cereri/{id}: agenția schimbă statusul și/sau completează prețul, alternativa, nota."""

    status: StatusCerere | None = None
    pret_final_eur: float | None = Field(default=None, gt=0)
    talent_alternativ_id: str | None = None
    nota_agentie: str | None = Field(default=None, max_length=2000)


class ListaCereri(SchemaStricta):
    cereri: list[Cerere]


class TalentCerut(SchemaStricta):
    talent_id: str
    nume: str
    cereri: int


class PretNivel(SchemaStricta):
    """Cât s-a aprobat efectiv pe un nivel, față de mijlocul plajei estimate (calibrarea estimărilor)."""

    nivel: Nivel
    cereri_aprobate: int
    media_pret_aprobat_eur: float | None  # None = nicio cerere aprobată pe nivel
    mijloc_plaja_estimata_eur: float | None  # None la mega (Premium, la cerere)
    raport_real_estimat: float | None  # media / mijloc; >1 = tarifele reale sunt peste estimare


class StatisticiCereri(SchemaStricta):
    cereri_noi: int
    valoare_pipeline_eur: float  # suma bugetelor cererilor noi și în discuție (bugetele lipsă nu se adună)
    cereri_pipeline_fara_buget: int
    top_talente_cerute: list[TalentCerut]  # primele 3
    pret_real_vs_estimat: list[PretNivel]  # câte unul pe nivel
