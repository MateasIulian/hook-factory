"""Brand safety pe versuri: limbaj vulgar, alcool, droguri, violență, cu timpii exacți și un nivel
(ok / atentie / nepotrivit pentru branduri). Doar avertizează; nu blochează nimic.

1. Un lexicon (română și engleză) găsește candidații, cu timpii cuvântului (sau ai versului, fără timpi pe cuvinte).
2. Claude judecă fiecare candidat în context (ex. „vin” = a veni, „jaf” ca metaforă, greșeli de transcriere)
   și adaugă ce i-a scăpat lexiconului (slang, aluzii). Dacă apelul eșuează, rămâne verdictul lexiconului.
"""

import json
import logging
import re
import unicodedata
from typing import Literal

from app.models.baza import SchemaStricta
from app.models.piesa import Cuvant, Vers
from app.services import stocare
from app.services.claude import EroareClaude, cere_structurat

log = logging.getLogger(__name__)

Nivel = Literal["ok", "atentie", "nepotrivit"]
Categorie = Literal["limbaj_vulgar", "alcool", "droguri", "violenta"]
ORDINE: dict[str, int] = {"ok": 0, "atentie": 1, "nepotrivit": 2}
FISIER = "brand_safety.json"

# Cuvinte normalizate (litere mici, fără diacritice) → (categorie, nivelul implicit). Cele ambigue („vin”, „pahare”,
# „iarba”, „high”) intră ca „atentie”: le lămurește verificarea în context.
LEXICON: dict[str, tuple[str, str]] = {
    **{c: ("limbaj_vulgar", "nepotrivit") for c in (
        "bitch", "bitches", "fuck", "fucking", "fucked", "fucker", "motherfucker", "shit", "pussy", "dick", "cunt",
        "whore", "slut", "nigga", "pula", "pulii", "pizda", "pizdei", "muie", "fut", "fute", "futu", "futut", "curva",
        "curve", "tarfa", "coaie", "coaiele", "cacat")},
    **{c: ("limbaj_vulgar", "atentie") for c in ("damn", "hell", "ass", "dracu", "dracului", "naiba", "sexy")},
    **{c: ("alcool", "atentie") for c in (
        "alcool", "alcohol", "bere", "beri", "beer", "vin", "wine", "vodca", "votca", "vodka", "whisky", "whiskey",
        "tequila", "gin", "rom", "sampanie", "champagne", "prosecco", "shot", "shots", "shoturi", "beat", "beata",
        "beti", "drunk", "mahmur", "betie", "cocktail", "cocteil", "drink", "drinks", "liquor", "pahar", "pahare",
        "paharele", "paharul")},
    **{c: ("droguri", "nepotrivit") for c in (
        "drog", "droguri", "drugs", "joint", "jointuri", "cocaina", "cocaine", "coke", "praf", "prafuri", "mdma",
        "molly", "xanax", "lean", "weed", "heroina", "heroin", "ketamina", "marijuana", "canabis", "hasis")},
    **{c: ("droguri", "atentie") for c in ("iarba", "high", "pastile", "trip", "dealer")},
    **{c: ("violenta", "nepotrivit") for c in (
        "arma", "arme", "pistol", "pistolul", "glont", "gloante", "omor", "omoara", "ucid", "ucide", "impusc",
        "impuscat", "gun", "guns", "kill", "killing", "murder", "shoot", "shooting")},
    **{c: ("violenta", "atentie") for c in (
        "crima", "crime", "sange", "blood", "cutit", "knife", "bataie", "jaf", "violenta", "moara", "mor")},
}


class Element(SchemaStricta):
    de_la: float
    pana_la: float
    categorie: Categorie
    text: str  # cuvântul sau versul problematic, cum apare în transcriere
    nivel: Nivel
    motiv: str  # pe scurt, în română


class RaportBrandSafety(SchemaStricta):
    nivel_general: Nivel
    rezumat: str  # o propoziție, în română
    elemente: list[Element]


def normalizeaza(cuvant: str) -> str:
    fara_diacritice = unicodedata.normalize("NFKD", cuvant.casefold())
    return "".join(c for c in fara_diacritice if not unicodedata.combining(c)).strip(".,!?;:\"'„”()-–…")


def candidati_lexicon(versuri: list[Vers], cuvinte: list[Cuvant]) -> list[Element]:
    """Ce găsește lexiconul: pe cuvinte (timpi exacți), sau pe versuri când nu există timpi pe cuvinte."""
    rezultat = []
    if cuvinte:
        for c in cuvinte:
            if gasit := LEXICON.get(normalizeaza(c.text)):
                rezultat.append(Element(de_la=c.de_la, pana_la=c.pana_la, categorie=gasit[0], text=c.text,
                                        nivel=gasit[1], motiv="lexicon"))
        return rezultat
    for v in versuri:
        for cuvant in re.findall(r"[\w'-]+", v.text):
            if gasit := LEXICON.get(normalizeaza(cuvant)):
                rezultat.append(Element(de_la=v.de_la, pana_la=v.pana_la, categorie=gasit[0], text=cuvant,
                                        nivel=gasit[1], motiv="lexicon (timpii versului)"))
    return rezultat


def nivel_general(elemente: list[Element]) -> str:
    return max((e.nivel for e in elemente), key=ORDINE.__getitem__, default="ok")


SISTEM = """Ești analist de brand safety pentru versurile unei piese folosite în clipuri sponsorizate pe TikTok.
Primești versurile, cu timpii lor (transcriere automată, cu posibile greșeli), și candidații găsiți de un lexicon pe 4
categorii: limbaj_vulgar, alcool, droguri, violenta. Unii candidați sunt falși: „vin” poate fi verbul „a veni”,
„pahare” la o petrecere nu înseamnă neapărat alcool, „jaf” sau „crimă” pot fi metafore jucăușe, iar un cuvânt poate fi
o greșeală de transcriere.
Pentru fiecare candidat decide, în context, nivelul: `ok` (fals pozitiv sau inofensiv), `atentie` (aluzie, ambiguu,
limbaj ușor; unele branduri l-ar evita) sau `nepotrivit` (vulgaritate clară, droguri, violență explicită, alcool
glorificat). Păstrează timpii candidaților. Adaugă și ce a scăpat lexiconului (slang, aluzii, expresii), cu timpii
versului. În `motiv`, o propoziție scurtă. `nivel_general` = cel mai sever nivel rămas; `rezumat` = o propoziție."""


def verifica_in_context(versuri: list[Vers], candidati: list[Element]) -> RaportBrandSafety:
    mesaj = "\n".join([
        "Versuri (secunde de la începutul piesei):",
        *[f"{v.de_la:7.2f}–{v.pana_la:7.2f}  {v.text}" for v in versuri],
        "",
        "Candidați din lexicon:",
        *([f"{e.de_la:.2f}–{e.pana_la:.2f}  [{e.categorie}, implicit {e.nivel}]  {e.text}" for e in candidati] or ["(niciunul)"]),
    ])
    return cere_structurat(SISTEM, mesaj, RaportBrandSafety)


def analizeaza(piesa_id: str) -> RaportBrandSafety:
    """Raportul de brand safety al piesei, salvat lângă ea (`brand_safety.json`)."""
    versuri = stocare.citeste_versuri_timp(piesa_id)
    cale_cuvinte = stocare.dir_piesa(piesa_id) / stocare.FISIER_CUVINTE_TIMP
    cuvinte = [Cuvant.model_validate(c) for c in json.loads(cale_cuvinte.read_text("utf-8"))] if cale_cuvinte.is_file() else []
    candidati = candidati_lexicon(versuri, cuvinte)
    try:
        raport = verifica_in_context(versuri, candidati)
    except EroareClaude:
        log.exception("Verificarea în context a eșuat; rămâne verdictul lexiconului.")
        raport = RaportBrandSafety(nivel_general=nivel_general(candidati), rezumat="Doar lexiconul (fără context).",
                                   elemente=candidati)
    raport = raport.model_copy(update={"elemente": sorted(raport.elemente, key=lambda e: e.de_la)})
    (stocare.dir_piesa(piesa_id) / FISIER).write_text(raport.model_dump_json(indent=2), encoding="utf-8")
    return raport


def citeste(piesa_id: str) -> RaportBrandSafety | None:
    cale = stocare.dir_piesa(piesa_id) / FISIER
    return RaportBrandSafety.model_validate_json(cale.read_text("utf-8")) if cale.is_file() else None


def in_interval(raport: RaportBrandSafety, de_la: float, pana_la: float) -> list[Element]:
    """Elementele care nu sunt `ok` și se aud între `de_la` și `pana_la` (secunde din piesă)."""
    return [e for e in raport.elemente if e.nivel != "ok" and e.pana_la > de_la and e.de_la < pana_la]
