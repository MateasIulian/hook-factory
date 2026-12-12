"""Estimarea de reach și costul pe 1.000 de vizualizări (CPM): funcții pure, fără Claude. Nu intră în scor.

Vizualizări estimate = vizualizările mediane TikTok × numărul de livrabile.
Cost estimat = mijlocul plajei de preț a nivelului (EUR pe livrabil) × numărul de livrabile.
CPM = cost estimat / vizualizări estimate × 1.000, rotunjit (deci mijlocul plajei / mediane × 1.000).
"""

from app.models.talente import Ordonare, Platforma, Reach, Recomandare, Talent
from app.services.talente import config as c


def mijloc_plaja(nivel: str) -> float | None:
    """Mijlocul plajei de preț pe livrabil; None la mega (fără plajă, „Premium, la cerere”)."""
    plaja = c.PLAJE_PRET[nivel]
    return None if plaja is None else (plaja[0] + plaja[1]) / 2


def cost_estimat(nivel: str, nr_livrabile: int) -> int | None:
    mijloc = mijloc_plaja(nivel)
    return None if mijloc is None else round(mijloc * nr_livrabile)


def cpm(cost: int | None, vizualizari: int | None) -> int | None:
    """Costul pe 1.000 de vizualizări; None dacă lipsește costul sau vizualizările (niciodată 0 din lipsă de date)."""
    if cost is None or not vizualizari:
        return None
    return round(cost / vizualizari * 1000)


def nota(mediane: int | None, nivel: str, platforme_dorite: list[Platforma] | None) -> str | None:
    parti = []
    if mediane is None:
        parti.append(c.NOTA_FARA_DATE)
    if c.PLAJE_PRET[nivel] is None:
        parti.append(c.TEXT_PREMIUM)
    if "tiktok" not in (platforme_dorite or []):
        parti.append(c.NOTA_PE_TIKTOK)
    return "; ".join(parti) or None


def afisare_principala(platforme_dorite: list[Platforma] | None) -> bool:
    """Reach-ul e pe TikTok: dacă brandul a ales platforme fără TikTok, interfața îl arată doar ca notă."""
    return not platforme_dorite or "tiktok" in platforme_dorite


def estimeaza_reach(talent: Talent, nr_livrabile: int, platforme_dorite: list[Platforma] | None) -> Reach:
    mediane = talent.tiktok_vizualizari_mediane
    vizualizari = mediane * nr_livrabile if mediane is not None else None
    cost = cost_estimat(talent.nivel, nr_livrabile) if mediane is not None else None
    return Reach(
        vizualizari_mediane=mediane,
        nr_livrabile=nr_livrabile,
        vizualizari_estimate=vizualizari,
        cost_estimat_eur=cost,
        cpm_estimat_eur=cpm(cost, vizualizari),
        nota=nota(mediane, talent.nivel, platforme_dorite),
        afisare_principala=afisare_principala(platforme_dorite),
    )


def ordoneaza(recomandari: list[Recomandare], ordonare: Ordonare) -> list[Recomandare]:
    """„potrivire”: ordinea scorului (neschimbată). „rentabilitate”: CPM crescător, cele fără CPM la final;
    la egalitate rămâne ordinea scorului."""
    if ordonare == "potrivire":
        return recomandari

    def cheie(r: Recomandare) -> tuple[bool, int]:
        valoare = r.reach.cpm_estimat_eur if r.reach else None
        return (valoare is None, valoare or 0)

    return sorted(recomandari, key=cheie)
