"""Modelele potrivirii brand ↔ talente GTU: catalogul, cererea brandului, profilul, răspunsul.

Toate resping câmpurile necunoscute (`extra="forbid"`). `None` înseamnă necunoscut, nu zero sau fals.
Valorile și publicul talentelor sunt estimări: în răspuns rămân marcate cu `estimat: true`.
"""

from types import ModuleType
from typing import Any, Literal, Self

from pydantic import Field, ValidationInfo, field_validator, model_validator

from app.models.baza import SchemaStricta
from app.services.talente.config import (
    LIMITA_IMPLICITA,
    LIMITA_MAXIMA,
    NR_LIVRABILE_IMPLICIT,
    NR_LIVRABILE_MAXIM,
)
from app.services.talente.text import doar_permise

Platforma = Literal["instagram", "tiktok", "facebook", "youtube"]
Nivel = Literal["micro", "mid", "macro", "mega"]
Componenta = Literal["valori", "public", "nisa", "buget", "platforme"]
TipRisc = Literal["conflict_categorie", "atentie_brand", "date_vechi", "public_necunoscut"]
GeneratDe = Literal["claude", "fallback"]
Ordonare = Literal["potrivire", "rentabilitate"]  # rentabilitate = CPM crescător, null la final
# live_partial: doar unele platforme citite live; live_complet: toate (catalogul de 38, 13.12)
CalitateDate = Literal["live_partial", "live_complet"]
CalitatePotrivire = Literal["buna", "partiala", "slaba"]  # v5.9, pe scorul final: ≥60, 45–59, ≤44


def _vocabular() -> ModuleType:
    """Vocabularul din catalog (import întârziat: catalogul se validează cu modelele de aici)."""
    from app.services.talente import vocabular

    return vocabular


def _din_vocabular(valori: list[str], permise: list[str]) -> list[str]:
    straine = [v for v in valori if v not in permise]
    if straine:
        raise ValueError(f"în afara vocabularului: {straine}")
    return list(dict.fromkeys(valori))


# --- Catalogul (data/talente.json) ---


class IntervalNivel(SchemaStricta):
    min: int
    max: int | None  # None = fără limită (mega)


class Meta(SchemaStricta):
    descriere: str
    accesat: str
    surse: str
    gdpr: str
    vocabular_valori: list[str]
    vocabular_ton: list[str]
    vocabular_categorii_brand: list[str]
    niveluri: dict[Nivel, IntervalNivel]
    regula_nivel: str
    null: str
    preturi: str


class Urmaritori(SchemaStricta):
    valoare: int
    sursa: str  # „live 2026-12-12” sau „GTU” (cifre posibil vechi)


class ValoareTalent(SchemaStricta):
    valoare: str
    sursa: str
    estimat: bool


class PublicEstimat(SchemaStricta):
    varsta: str | None  # ex. „18-24”; None = necunoscut
    potrivire_18_30: str | None = None
    interese: list[str]
    geografie: str | None = None
    baza_estimare: str | None = None
    estimat: bool


class BrandVizibil(SchemaStricta):
    nume: str
    categorie: str  # din _meta.vocabular_categorii_brand


class PlatformaPrincipala(SchemaStricta):
    platforma: Platforma
    urmaritori: int


class SursaTalent(SchemaStricta):
    url: str
    accesat: str


class Talent(SchemaStricta):
    id: str
    nume: str
    tip: str
    are_piese_global: bool | None  # păstrat din catalog; nu e folosit în potrivire
    categorii_gtu: list[str]
    url_profil_gtu: str
    platforme_listate: list[Platforma]
    urmaritori: dict[Platforma, Urmaritori]  # o platformă lipsă = talentul nu e acolo (zero)
    linkuri: dict[Platforma, str]
    total_afisat_gtu: int | None
    calitate_date: CalitateDate
    nota_date: str
    bio_rezumat: str
    tip_continut: list[str]
    ton: list[str]
    valori: list[ValoareTalent]
    public_estimat: PublicEstimat
    atentie_brand: list[str]
    tiktok_vizualizari_mediane: int | None
    continut_social: str
    branduri_vizibile: list[BrandVizibil]
    platforma_principala: PlatformaPrincipala
    total_platforme: int
    nivel_baza: str
    nivel: Nivel
    tiktok_rata_vizualizare: float | None
    sursa: SursaTalent


class Catalog(SchemaStricta):
    meta: Meta = Field(alias="_meta")
    talente: list[Talent]

    @model_validator(mode="after")
    def in_vocabular(self) -> Self:
        if probleme := probleme_vocabular(self):
            raise ValueError("Catalog invalid: " + "; ".join(probleme))
        return self


def probleme_vocabular(catalog: Catalog) -> list[str]:
    """Valorile, tonurile și categoriile talentelor care nu sunt în vocabularul din `_meta`; ID-urile repetate."""
    meta, probleme = catalog.meta, []
    ids = [t.id for t in catalog.talente]
    probleme += [f"ID repetat: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for t in catalog.talente:
        probleme += [f"{t.id}: valoarea {v.valoare}" for v in t.valori if v.valoare not in meta.vocabular_valori]
        probleme += [f"{t.id}: tonul {ton}" for ton in t.ton if ton not in meta.vocabular_ton]
        probleme += [
            f"{t.id}: categoria {b.categorie} ({b.nume})"
            for b in t.branduri_vizibile
            if b.categorie not in meta.vocabular_categorii_brand
        ]
    return probleme


# --- Cererea brandului ---


class PublicTinta(SchemaStricta):
    varsta_min: int = Field(ge=13, le=99)
    varsta_max: int = Field(ge=13, le=99)
    descriere: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def interval_corect(self) -> Self:
        if self.varsta_min > self.varsta_max:
            raise ValueError("varsta_min trebuie să fie cel mult varsta_max")
        return self

    def text(self) -> str:
        return f"{self.varsta_min}-{self.varsta_max}"


class BrandInput(SchemaStricta):
    nume: str = Field(min_length=1, max_length=120)
    site: str | None = Field(default=None, max_length=500)
    produs: str = Field(min_length=1, max_length=500)
    buget_eur: float | None = Field(default=None, ge=0)  # None = componenta `buget` devine neutră
    public_tinta: PublicTinta | None = None  # None = componenta `public` devine neutră
    platforme_dorite: list[Platforma] | None = None  # None sau [] = componenta `platforme` devine neutră
    valori_confirmate: list[str] | None = Field(default=None, max_length=3)  # înlocuiesc valorile propuse de AI
    poza_url: str | None = None  # acceptată pentru compatibilitate cu /idei; nu e folosită și nu se loghează

    @field_validator("valori_confirmate")
    @classmethod
    def valori_din_vocabular(cls, valori: list[str] | None) -> list[str] | None:
        return None if valori is None else _din_vocabular(valori, _vocabular().valori())


class ProfilCerere(BrandInput):
    """POST /profil-brand: brandul, plus ocolirea opțională a cache-ului de profiluri (v5.4)."""

    reimprospateaza: bool = False


class PotrivireCerere(ProfilCerere):
    limita: int = Field(default=LIMITA_IMPLICITA, ge=1, le=LIMITA_MAXIMA)
    nr_livrabile: int = Field(default=NR_LIVRABILE_IMPLICIT, ge=1, le=NR_LIVRABILE_MAXIM)  # v5.2: pentru reach
    ordonare: Ordonare = "potrivire"  # v5.2


# --- Profilul brandului ---


class ProfilClaude(SchemaStricta):
    """Profilul cerut de la Claude; vocabularele intră în schema JSON ca `enum`."""

    valori: list[str] = Field(max_length=3)  # ordonate după importanță
    ton: list[str]
    interese_public: list[str]
    categorii_relevante: list[str]
    # v5.9: 1–2 categorii tematice care descriu domeniul produsului, alese explicit de Claude (obligatorii în schema
    # trimisă lui); lipsesc din profilurile vechi din cache și din profilul de rezervă: atunci se folosesc primele
    # două teme din `categorii_relevante`
    teme_domeniu: list[str] = Field(default_factory=list, max_length=2)
    categorie_produs: str
    teme_evitate: list[str]
    rezumat: str

    @field_validator("valori", "ton")
    @classmethod
    def strict_din_vocabular(cls, valori: list[str], info: ValidationInfo) -> list[str]:
        vocabular = _vocabular()
        permise = vocabular.valori() if info.field_name == "valori" else vocabular.tonuri()
        return _din_vocabular(valori, permise)

    @field_validator("categorie_produs")
    @classmethod
    def categorie_din_vocabular(cls, categorie: str) -> str:
        if categorie not in _vocabular().categorii_brand():
            raise ValueError(f"categoria {categorie!r} nu e în vocabular_categorii_brand")
        return categorie

    @field_validator("interese_public", "categorii_relevante", "teme_domeniu")
    @classmethod
    def doar_din_catalog(cls, valori: list[str], info: ValidationInfo) -> list[str]:
        vocabular = _vocabular()
        permise = vocabular.interese() if info.field_name == "interese_public" else vocabular.categorii_nisa()
        return doar_permise(valori, permise)

    @classmethod
    def model_json_schema(cls, *args: Any, **kwargs: Any) -> dict[str, Any]:
        schema = super().model_json_schema(*args, **kwargs)
        vocabular, proprietati = _vocabular(), schema["properties"]
        for camp, permise in (
            ("valori", vocabular.valori()),
            ("ton", vocabular.tonuri()),
            ("interese_public", vocabular.interese()),
            ("categorii_relevante", vocabular.categorii_nisa()),
            ("teme_domeniu", vocabular.categorii_nisa()),
        ):
            proprietati[camp]["items"]["enum"] = permise
        proprietati["categorie_produs"]["enum"] = vocabular.categorii_brand()
        proprietati["teme_domeniu"]["minItems"] = 1  # Claude le alege mereu explicit
        schema["required"] = [*schema.get("required", []), "teme_domeniu"]
        return schema


class ProfilBrand(ProfilClaude):
    generat_de: GeneratDe
    site_citit: bool


# --- Explicațiile (Claude) ---


class ConceptCampanie(SchemaStricta):
    idee: str
    format: str  # ex. „Reel de 30 s, GRWM”
    platforma: Platforma
    livrabile: list[str]  # ex. ["1 Reel", "3 Stories"]


class ExplicatieTalent(SchemaStricta):
    talent_id: str
    motiv: str
    concept_campanie: ConceptCampanie


class ExplicatiiClaude(SchemaStricta):
    explicatii: list[ExplicatieTalent]


# --- Răspunsul /potrivire-talente ---


class ScorDetaliat(SchemaStricta):
    valori: float
    public: float
    nisa: float
    buget: float
    platforme: float
    modificator_atentie: float  # puncte, separat de componente


class ValoareEstimata(SchemaStricta):
    valoare: str
    estimat: Literal[True] = True


class PublicComparat(SchemaStricta):
    talent: str | None  # ex. „18-24”; None = necunoscut
    brand: str | None  # None = brandul nu a dat publicul țintă
    estimat: Literal[True] = True


class PlajaPret(SchemaStricta):
    min: int | None  # None la mega
    max: int | None
    moneda: str
    premium_la_cerere: bool
    afisare: str  # ex. „800–3.000 EUR” sau „Premium, la cerere”
    eticheta: str


class Risc(SchemaStricta):
    tip: TipRisc
    mesaj: str
    brand_existent: str | None = None  # doar la conflict_categorie
    categorie: str | None = None  # doar la conflict_categorie


class Reach(SchemaStricta):
    """Estimarea de reach pe TikTok și costul pe 1.000 de vizualizări (v5.2). Nu intră în scor."""

    platforma: Literal["tiktok"] = "tiktok"
    vizualizari_mediane: int | None  # None = date insuficiente
    nr_livrabile: int
    vizualizari_estimate: int | None  # mediane × livrabile
    cost_estimat_eur: int | None  # mijlocul plajei pe livrabil × livrabile; None la mega
    cpm_estimat_eur: int | None  # cost / vizualizări × 1.000; None la mega sau fără date
    estimat: Literal[True] = True
    nota: str | None  # „date insuficiente”, „Premium, la cerere”, „estimare pe TikTok”
    afisare_principala: bool = True  # v5.4: False dacă brandul a ales platforme fără TikTok (doar notă gri)


class Recomandare(SchemaStricta):
    talent_id: str
    nume: str
    nivel: Nivel
    scor: int  # 0–100
    scor_detaliat: ScorDetaliat
    componente_neutre: list[Componenta]  # date insuficiente, tratate neutru (0,5)
    valori_comune: list[ValoareEstimata]
    public: PublicComparat
    motiv: str
    concept_campanie: ConceptCampanie
    plaja_pret: PlajaPret
    in_buget: bool | None  # None = brandul nu a dat buget
    riscuri: list[Risc]
    reach: Reach | None = None  # v5.2
    calitate_potrivire: CalitatePotrivire  # v5.9
    motiv_calitate: str  # v5.9: de ce are eticheta (ex. nișă îndepărtată, scor plafonat)


class Exclus(SchemaStricta):
    talent_id: str
    nume: str
    motiv: str


class RaspunsPotrivire(SchemaStricta):
    profil_brand: ProfilBrand
    recomandari: list[Recomandare]
    excluse: list[Exclus]
    generat_de: GeneratDe  # „fallback” dacă profilul sau explicațiile nu au venit de la Claude
    durata_ms: int
    nota_catalog: str | None = None  # v5.9: textul cinstit când nicio recomandare nu e „buna”


# --- Catalogul pentru interfață (GET /talente) ---


class PlatformaPublica(SchemaStricta):
    platforma: Platforma
    urmaritori: int
    sursa: str | None


class TalentPublic(SchemaStricta):
    id: str
    nume: str
    tip: str
    nivel: Nivel
    platforma_principala: PlatformaPublica
    valori: list[ValoareEstimata]
    categorii: list[str]
    tip_continut: list[str]


class CatalogPublic(SchemaStricta):
    talente: list[TalentPublic]


class VocabularPublic(SchemaStricta):
    """Valorile, tonurile și categoriile de brand permise (GET /vocabular), ex. pentru confirmarea valorilor."""

    valori: list[str]
    tonuri: list[str]
    categorii_brand: list[str]
