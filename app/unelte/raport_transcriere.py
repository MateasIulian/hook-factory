"""Raportul transcrierii unei piese: cât de sigură e (porțiunile cu încredere mică), refrenul și hook-ul, cu timpi.

Încrederea vine din probabilitatea Whisper a fiecărui cuvânt (`cuvinte_timp.json`). Refrenul = versurile care se
repetă (aceleași cuvinte, în mare), grupate în secțiunile în care apar; hook-ul = versul repetat cel mai des.

    python -m app.unelte.raport_transcriere <piesa_id>
"""

import argparse
import json
import re

from app.models.piesa import Cuvant, Vers
from app.services import brand_safety, stocare
from app.services.fragment import candidati_fragment

PRAG_CUVANT = 0.5  # sub atât, cuvântul e nesigur
PRAG_VERS = 0.6  # sub atât (media cuvintelor), versul e nesigur
PAUZA_PORTIUNE = 1.5  # secunde: cuvintele nesigure mai apropiate formează o singură porțiune
PRAG_SEMANA = 0.6  # Jaccard pe cuvinte: două versuri sunt „același vers”
PAUZA_SECTIUNE = 12.0  # secunde între repetiții care despart două secțiuni de refren


def cuvinte_normalizate(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold()))


def seamana(a: str, b: str) -> bool:
    x, y = cuvinte_normalizate(a), cuvinte_normalizate(b)
    return bool(x | y) and len(x & y) / len(x | y) >= PRAG_SEMANA


def portiuni_nesigure(cuvinte: list[Cuvant]) -> list[tuple[float, float, str, float]]:
    """Cuvintele cu încredere sub PRAG_CUVANT, grupate în porțiuni: (de_la, pana_la, text, încrederea medie)."""
    grupuri: list[list[Cuvant]] = []
    for c in (c for c in cuvinte if c.probabilitate < PRAG_CUVANT):
        if grupuri and c.de_la - grupuri[-1][-1].pana_la <= PAUZA_PORTIUNE:
            grupuri[-1].append(c)
        else:
            grupuri.append([c])
    return [(g[0].de_la, g[-1].pana_la, " ".join(c.text for c in g), sum(c.probabilitate for c in g) / len(g))
            for g in grupuri]


def incredere_versuri(versuri: list[Vers], cuvinte: list[Cuvant]) -> list[tuple[Vers, float]]:
    """Fiecare vers cu încrederea medie a cuvintelor lui."""
    rezultat = []
    for v in versuri:
        ale_lui = [c.probabilitate for c in cuvinte if v.de_la <= c.de_la and c.pana_la <= v.pana_la]
        rezultat.append((v, sum(ale_lui) / len(ale_lui) if ale_lui else 0.0))
    return rezultat


def grupuri_repetate(versuri: list[Vers]) -> list[list[Vers]]:
    """Versurile care se repetă (cel puțin de două ori), grupate; cele mai repetate primele."""
    grupuri: list[list[Vers]] = []
    for v in versuri:
        grup = next((g for g in grupuri if seamana(g[0].text, v.text)), None)
        if grup:
            grup.append(v)
        else:
            grupuri.append([v])
    return sorted((g for g in grupuri if len(g) >= 2), key=lambda g: (-len(g), g[0].de_la))


def sectiuni_refren(grupuri: list[list[Vers]]) -> list[tuple[float, float]]:
    """Unde apare refrenul: repetițiile celor mai repetate versuri, grupate în secțiuni continue."""
    if not grupuri:
        return []
    maxim = len(grupuri[0])
    repetate = sorted((v for g in grupuri if len(g) >= max(2, maxim - 1) for v in g), key=lambda v: v.de_la)
    sectiuni: list[list[float]] = []
    for v in repetate:
        if sectiuni and v.de_la - sectiuni[-1][1] <= PAUZA_SECTIUNE:
            sectiuni[-1][1] = max(sectiuni[-1][1], v.pana_la)
        else:
            sectiuni.append([v.de_la, v.pana_la])
    return [(a, b) for a, b in sectiuni]


ETICHETE_NIVEL = {"ok": "ok", "atentie": "ATENȚIE", "nepotrivit": "NEPOTRIVIT pentru branduri"}


def linii_brand_safety(piesa_id: str, sectiuni: list[tuple[float, float]]) -> list[str]:
    """Raportul de brand safety, afișat lângă hook: nivelul general și fiecare caz, marcat dacă e în refren."""
    raport = brand_safety.citeste(piesa_id) or brand_safety.analizeaza(piesa_id)
    linii = [f"BRAND SAFETY (doar avertisment): {ETICHETE_NIVEL[raport.nivel_general]}. {raport.rezumat}"]
    for e in raport.elemente:
        if e.nivel == "ok":
            continue
        in_refren = any(e.pana_la > a and e.de_la < b for a, b in sectiuni)
        linii.append(f"  {minsec(e.de_la)}–{minsec(e.pana_la)}  {ETICHETE_NIVEL[e.nivel]:<10} {e.categorie:<13} "
                     f"„{e.text}”{'  [ÎN REFREN]' if in_refren else ''}  {e.motiv}")
    return linii


def minsec(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def raport(piesa_id: str) -> str:
    versuri = stocare.citeste_versuri_timp(piesa_id)
    cale_cuvinte = stocare.dir_piesa(piesa_id) / stocare.FISIER_CUVINTE_TIMP
    cuvinte = [Cuvant.model_validate(c) for c in json.loads(cale_cuvinte.read_text("utf-8"))]
    analiza = stocare.citeste_analiza(piesa_id)
    medie = sum(c.probabilitate for c in cuvinte) / len(cuvinte)
    linii = [f"PIESA {piesa_id} „{stocare.titlu_cu_artist(piesa_id)}”: {analiza.durata:.0f} s, {analiza.bpm:.0f} BPM, "
             f"{len(versuri)} versuri, {len(cuvinte)} cuvinte, încredere medie {medie:.2f}, "
             f"{sum(c.probabilitate < PRAG_CUVANT for c in cuvinte)} cuvinte sub {PRAG_CUVANT}"]
    linii.append("PORȚIUNI CU ÎNCREDERE MICĂ (cuvinte):")
    linii += [f"  {minsec(a)}–{minsec(b)}  ({p:.2f})  {t}" for a, b, t, p in portiuni_nesigure(cuvinte)] or ["  —"]
    linii.append(f"VERSURI CU ÎNCREDERE MEDIE SUB {PRAG_VERS}:")
    linii += [f"  {minsec(v.de_la)}  ({p:.2f})  {v.text}" for v, p in incredere_versuri(versuri, cuvinte) if p < PRAG_VERS] or ["  —"]
    grupuri = grupuri_repetate(versuri)
    linii.append("VERSURI REPETATE (refren și hook):")
    for g in grupuri[:6]:
        linii.append(f"  {len(g)}×  „{g[0].text}”  la " + ", ".join(minsec(v.de_la) for v in g))
    sectiuni = sectiuni_refren(grupuri)
    linii.append("SECȚIUNI DE REFREN: " + (", ".join(f"{minsec(a)}–{minsec(b)}" for a, b in sectiuni) or "—"))
    linii += linii_brand_safety(piesa_id, sectiuni)
    linii.append("FRAGMENTE DE 10 S CU ENERGIA CEA MAI MARE: " + ", ".join(
        f"{minsec(c.start)} (energie {c.energie_medie:.2f}, salt la +{c.moment_cheie:.1f} s)" for c in candidati_fragment(analiza, 10)))
    return "\n".join(linii)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("piese", nargs="+")
    for piesa_id in parser.parse_args().piese:
        print(raport(piesa_id), end="\n\n")


if __name__ == "__main__":
    main()
