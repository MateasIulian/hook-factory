"""Motivul și conceptul de campanie pentru talentele recomandate: un singur apel `claude -p`, cu fallback din șablon.

Claude primește doar câmpuri din catalog (fără linkuri, note interne sau `are_piese_global`) și scorurile calculate.
Explicațiile venite toate de la Claude stau în cache-ul persistent data/cache_explicatii.json, după profilul brandului,
datele brandului trimise în prompt și talentele din top, în ordine: același demo, același text, în câteva secunde.
"""

import hashlib
import json
import logging
from typing import Any

from app.config import RADACINA
from app.models.talente import (
    BrandInput,
    ConceptCampanie,
    ExplicatieTalent,
    ExplicatiiClaude,
    GeneratDe,
    Platforma,
    ProfilBrand,
    Talent,
)
from app.services.claude import EroareClaude, cere_structurat
from app.services.talente.apel_claude import Termen, optiuni
from app.services.talente.cache_json import CacheJson
from app.services.talente.calitate import calitate_potrivire, motiv_calitate
from app.services.talente.config import CONCEPT_PE_PLATFORMA, PRAG_MOTIV_REZERVA
from app.services.talente.prompturi import SISTEM_EXPLICATII, mesaj_explicatii
from app.services.talente.reach import estimeaza_reach
from app.services.talente.scorare import Evaluare
from app.services.talente.text import eticheta, etichete

log = logging.getLogger(__name__)

CAMPURI_BRAND_PROMPT = {"nume", "produs", "public_tinta", "platforme_dorite"}  # ce intră din brand în prompt
VERSIUNE_PROMPT = 2  # v5.9: calitatea potrivirii și reach-ul intră în prompt; explicațiile vechi nu se mai refolosesc
CACHE: CacheJson[dict[str, ExplicatieTalent]] = CacheJson(
    RADACINA / "data" / "cache_explicatii.json", dict[str, ExplicatieTalent]
)


def cheie_cache(brand: BrandInput, profil: ProfilBrand, evaluari: list[Evaluare]) -> str:
    """Profilul brandului + datele brandului din prompt + talentele din top (ID și calitatea), în ordine."""
    date = {
        "versiune": VERSIUNE_PROMPT,
        "profil": profil.model_dump(mode="json"),
        "brand": brand.model_dump(mode="json", include=CAMPURI_BRAND_PROMPT),
        "talente": [e.talent.id for e in evaluari],
        "calitati": [calitate_potrivire(round(e.scor)) for e in evaluari],
    }
    return hashlib.sha256(json.dumps(date, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def explica(
    brand: BrandInput, profil: ProfilBrand, evaluari: list[Evaluare], termen: Termen, reimprospateaza: bool = False
) -> tuple[dict[str, ExplicatieTalent], GeneratDe]:
    """O explicație pe talent (după ID) și sursa lor: „claude” doar dacă toate au venit de la Claude.

    Din cache, dacă există (și `reimprospateaza` e False); un rezultat complet de la Claude intră în cache."""
    if not evaluari:
        return {}, "claude"
    cheie = cheie_cache(brand, profil, evaluari)
    if not reimprospateaza and (salvate := CACHE.citeste(cheie)) is not None:
        log.info("Explicații din cache pentru %s", brand.nume)
        return salvate, "claude"
    explicatii, generat = explicatii_noi(brand, profil, evaluari, termen)
    if generat == "claude":  # fallback-ul (fie și parțial) nu intră în cache
        CACHE.salveaza(cheie, explicatii)
    return explicatii, generat


def explicatii_noi(
    brand: BrandInput, profil: ProfilBrand, evaluari: list[Evaluare], termen: Termen
) -> tuple[dict[str, ExplicatieTalent], GeneratDe]:
    rezerva = {e.talent.id: explicatie_rezerva(e, brand) for e in evaluari}
    talente = {e.talent.id: e.talent for e in evaluari}
    primite = {
        e.talent_id: pe_platforma_talentului(e, talente[e.talent_id], brand)
        for e in cere_explicatii(brand, profil, evaluari, termen)
        if e.talent_id in talente
    }
    generat: GeneratDe = "claude" if primite.keys() == rezerva.keys() else "fallback"
    if generat == "fallback":
        log.warning("Explicații din șablon pentru %s", sorted(rezerva.keys() - primite.keys()))
    return rezerva | primite, generat


def cere_explicatii(
    brand: BrandInput, profil: ProfilBrand, evaluari: list[Evaluare], termen: Termen
) -> list[ExplicatieTalent]:
    """Explicațiile de la Claude sau listă goală dacă apelul pică ori nu mai e timp (fără retry)."""
    if (optiuni_apel := optiuni(termen)) is None:
        log.warning("Nu mai e timp pentru explicații")
        return []
    mesaj = mesaj_explicatii(brand, profil, [date_talent(e, brand) for e in evaluari])
    try:
        return cere_structurat(SISTEM_EXPLICATII, mesaj, ExplicatiiClaude, optiuni_apel).explicatii
    except EroareClaude as exc:
        log.warning("Explicațiile au eșuat: %s", str(exc)[:300])
        return []


def date_talent(evaluare: Evaluare, brand: BrandInput) -> dict[str, Any]:
    """Doar câmpurile din catalog relevante pentru potrivire, plus scorurile, calitatea potrivirii și reach-ul calculate."""
    t = evaluare.talent
    reach = estimeaza_reach(t, 1, brand.platforme_dorite)  # CPM-ul nu depinde de numărul de livrabile
    return {
        "talent_id": t.id,
        "nume": t.nume,
        "tip": t.tip,
        "nivel": t.nivel,
        "categorii_gtu": t.categorii_gtu,
        "tip_continut": t.tip_continut,
        "ton": t.ton,
        "valori_estimate": [v.valoare for v in t.valori],
        "public_estimat": t.public_estimat.model_dump(include={"varsta", "interese", "geografie"}),
        "bio_rezumat": t.bio_rezumat,
        "continut_social": t.continut_social,
        "atentie_brand": t.atentie_brand,
        "branduri_vizibile": [b.model_dump() for b in t.branduri_vizibile],
        "urmaritori": {p: u.valoare for p, u in t.urmaritori.items()},
        "scor": round(evaluare.scor),
        "scor_detaliat": evaluare.scor_detaliat.model_dump(),
        "valori_comune": evaluare.valori_comune,
        "calitate_potrivire": calitate_potrivire(round(evaluare.scor)),
        "motiv_calitate": motiv_calitate(evaluare),
        "reach_tiktok": {
            "vizualizari_mediane_pe_clip": reach.vizualizari_mediane,
            "cpm_estimat_eur": reach.cpm_estimat_eur,
            "nota": reach.nota,
        },
    }


def platforma_recomandata(talent: Talent, dorite: list[Platforma] | None) -> Platforma:
    """Platforma dorită de brand pe care talentul are cei mai mulți urmăritori; altfel, platforma lui principală."""
    comune = [p for p in dorite or [] if p in talent.urmaritori]
    if not comune:
        return talent.platforma_principala.platforma
    return max(comune, key=lambda p: talent.urmaritori[p].valoare)


def pe_platforma_talentului(explicatie: ExplicatieTalent, talent: Talent, brand: BrandInput) -> ExplicatieTalent:
    """Conceptul rămâne pe o platformă unde talentul chiar e prezent."""
    concept = explicatie.concept_campanie
    if concept.platforma in talent.urmaritori:
        return explicatie
    platforma = platforma_recomandata(talent, brand.platforme_dorite)
    return explicatie.model_copy(update={"concept_campanie": concept.model_copy(update={"platforma": platforma})})


def motiv_rezerva(evaluare: Evaluare, brand: BrandInput) -> str:
    """Motivul din șablon, din componentele cu scor mare; la potrivirea parțială sau slabă începe cu limita ei."""
    limita = [] if calitate_potrivire(round(evaluare.scor)) == "buna" else [motiv_calitate(evaluare)]
    return " ".join([*limita, *puncte_tari(evaluare, brand)])


def puncte_tari(evaluare: Evaluare, brand: BrandInput) -> list[str]:
    parti = []
    if evaluare.valori_comune:
        parti.append("Valori comune: " + ", ".join(etichete(evaluare.valori_comune)) + ".")
    public = evaluare.componente["public"]
    if public is not None and public >= PRAG_MOTIV_REZERVA and brand.public_tinta:
        varsta = evaluare.talent.public_estimat.varsta
        parti.append(f"Public estimat {varsta}, care se suprapune cu ținta brandului ({brand.public_tinta.text()}).")
    if evaluare.categorii_comune:
        parti.append("Nișă comună: " + ", ".join(etichete(evaluare.categorii_comune)) + ".")
    if not parti:
        cunoscute = {n: v for n, v in evaluare.componente.items() if v is not None}
        cea_mai_buna = max(cunoscute, key=cunoscute.__getitem__) if cunoscute else "scorul total"
        parti.append(f"Cea mai bună potrivire la: {cea_mai_buna}.")
    return parti


def concept_rezerva(talent: Talent, brand: BrandInput) -> ConceptCampanie:
    platforma = platforma_recomandata(talent, brand.platforme_dorite)
    format_, livrabile = CONCEPT_PE_PLATFORMA[platforma]
    continut = eticheta(talent.tip_continut[0]) if talent.tip_continut else "conținutul obișnuit"
    idee = f"{brand.nume} ({brand.produs}) apare natural în conținutul de tip {continut} al talentului, fără ton de reclamă."
    return ConceptCampanie(idee=idee, format=format_, platforma=platforma, livrabile=list(livrabile))


def explicatie_rezerva(evaluare: Evaluare, brand: BrandInput) -> ExplicatieTalent:
    return ExplicatieTalent(
        talent_id=evaluare.talent.id,
        motiv=motiv_rezerva(evaluare, brand),
        concept_campanie=concept_rezerva(evaluare.talent, brand),
    )
