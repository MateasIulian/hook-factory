"""Calitatea potrivirii (v5.9): eticheta pe scorul final, motivul ei și nota cinstită despre catalog. Funcții pure."""

from app.models.talente import CalitatePotrivire, Recomandare
from app.services.talente import config as c
from app.services.talente.scorare import Evaluare
from app.services.talente.text import etichete

ETICHETE: dict[CalitatePotrivire, str] = {
    "buna": "Potrivire bună",
    "partiala": "Potrivire parțială",
    "slaba": "Potrivire slabă",
}
SLABICIUNI: dict[str, str] = {
    "valori": "puține valori comune",
    "public": "public doar parțial suprapus",
    "nisa": "nișă doar parțial comună",
    "buget": "bugetul nu acoperă plaja nivelului",
    "platforme": "prezență slabă pe platformele dorite",
}


def calitate_potrivire(scor: int) -> CalitatePotrivire:
    """Pe scorul final rotunjit (cel din răspuns): bună de la 60, parțială de la 45, altfel slabă."""
    if scor >= c.PRAG_CALITATE_BUNA:
        return "buna"
    if scor >= c.PRAG_CALITATE_PARTIALA:
        return "partiala"
    return "slaba"


def motiv_nisa_indepartata(evaluare: Evaluare) -> str:
    """Temele apar cu denumirile pentru oameni, fără dubluri; temele secundare comune se spun separat."""
    domeniu, secundare = etichete(evaluare.teme_domeniu), etichete(evaluare.teme_comune)
    text = f"Nișă îndepărtată: nicio temă de domeniu a brandului ({', '.join(domeniu)}) nu apare în conținutul talentului"
    if secundare:
        text += f" (are în comun doar: {', '.join(secundare)})"
    return f"{text}; scorul final e limitat la cel mult {c.PLAFON_NISA}."


def motiv_calitate(evaluare: Evaluare) -> str:
    """De ce are talentul eticheta lui: pragul de nișă, temele comune sau componentele slabe."""
    if evaluare.sub_prag_nisa:
        return motiv_nisa_indepartata(evaluare)
    scor = round(evaluare.scor)
    calitate = calitate_potrivire(scor)
    inceput = f"{ETICHETE[calitate]} (scor {scor})"
    if calitate == "buna":
        comune = etichete(evaluare.teme_comune)
        return f"{inceput}: teme comune cu brandul: {', '.join(comune)}." if comune else f"{inceput}."
    slabe = [
        SLABICIUNI[nume]
        for nume, valoare in evaluare.componente.items()
        if valoare is not None and valoare < c.PRAG_COMPONENTA_SLABA
    ]
    if slabe:
        return f"{inceput}: {', '.join(slabe)}."
    return f"{inceput}: sub pragul de {c.PRAG_CALITATE_BUNA} pentru o potrivire bună."


def nota_catalog(recomandari: list[Recomandare]) -> str | None:
    """Spune cinstit când nicio recomandare nu e „bună”; recomandările rămân, ca alternative."""
    return None if any(r.calitate_potrivire == "buna" for r in recomandari) else c.NOTA_CATALOG
