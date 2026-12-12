"""Panoul agenției GTU: cererile brandurilor, schimbarea statusului (cu tranziții validate) și statisticile.

GDPR: `contact_email` nu apare în loguri; logurile au doar ID-ul cererii, talentul și statusul.
"""

import logging
from collections import Counter
from datetime import UTC, datetime
from statistics import mean

from app.models.cereri import (
    ActualizareCerere,
    Cerere,
    CerereNoua,
    CopieRecomandare,
    PretNivel,
    SchimbareStatus,
    StatisticiCereri,
    StatusCerere,
    TalentCerut,
)
from app.models.talente import Recomandare, Talent
from app.services.stocare import genereaza_id
from app.services.talente import stocare_cereri, vocabular
from app.services.talente.catalog import talent as talent_din_catalog
from app.services.talente.reach import mijloc_plaja

log = logging.getLogger(__name__)

TRANZITII: dict[str, frozenset[str]] = {
    "noua": frozenset({"in_discutie", "aprobata", "respinsa"}),
    "in_discutie": frozenset({"aprobata", "respinsa"}),
    "aprobata": frozenset(),  # finală
    "respinsa": frozenset(),  # finală
}
IN_PIPELINE = frozenset({"noua", "in_discutie"})
TOP_TALENTE = 3


class CerereInexistenta(Exception):
    """Nu există cerere cu acest ID (404)."""


class TranzitieInvalida(Exception):
    """Statusul nu se poate schimba așa (409)."""


class DateInvalide(Exception):
    """Talent inexistent, recomandare pentru alt talent, aprobare fără preț (422)."""


def acum() -> datetime:
    return datetime.now(UTC)


def cere_talent(talent_id: str) -> Talent:
    if (gasit := talent_din_catalog(talent_id)) is None:
        raise DateInvalide(f"Talentul {talent_id!r} nu există în catalog.")
    return gasit


def copie_recomandare(recomandare: Recomandare | None, rezumat_profil: str | None) -> CopieRecomandare | None:
    if recomandare is None:
        return None
    return CopieRecomandare(
        scor=recomandare.scor,
        concept_campanie=recomandare.concept_campanie,
        reach=recomandare.reach,
        plaja_pret=recomandare.plaja_pret,
        riscuri=recomandare.riscuri,
        rezumat_profil=rezumat_profil,
    )


# --- Crearea și citirea ---


def creeaza(noua: CerereNoua) -> Cerere:
    talent = cere_talent(noua.talent_id)
    if noua.recomandare and noua.recomandare.talent_id != talent.id:
        raise DateInvalide("Recomandarea trimisă e pentru alt talent decât `talent_id`.")
    ora = acum()
    cerere = Cerere(
        id=genereaza_id("c"),
        creat_la=ora,
        brand=noua.brand,
        talent_id=talent.id,
        talent_nume=talent.nume,
        recomandare=copie_recomandare(noua.recomandare, noua.rezumat_profil),
        status="noua",
        istoric=[SchimbareStatus(status="noua", ora=ora)],
    )
    stocare_cereri.modifica(lambda cereri: cereri.append(cerere))
    log.info("Cerere nouă %s pentru %s", cerere.id, talent.id)
    return cerere


def lista(status: StatusCerere | None = None) -> list[Cerere]:
    """Cererile (opțional, doar cu un status), cea mai nouă prima."""
    cereri = [c for c in stocare_cereri.citeste() if status is None or c.status == status]
    return sorted(cereri, key=lambda c: (c.creat_la, c.id), reverse=True)


def detaliu(cerere_id: str) -> Cerere:
    cereri = stocare_cereri.citeste()
    return cereri[pozitia(cereri, cerere_id)]


def pozitia(cereri: list[Cerere], cerere_id: str) -> int:
    index = next((i for i, c in enumerate(cereri) if c.id == cerere_id), None)
    if index is None:
        raise CerereInexistenta(cerere_id)
    return index


# --- Schimbarea statusului ---


def actualizeaza(cerere_id: str, schimbare: ActualizareCerere) -> Cerere:
    def aplica(cereri: list[Cerere]) -> Cerere:
        index = pozitia(cereri, cerere_id)
        cereri[index] = cu_schimbarea(cereri[index], schimbare, acum())
        return cereri[index]

    cerere = stocare_cereri.modifica(aplica)  # o excepție oprește scrierea: fișierul rămâne neschimbat
    log.info("Cerere %s: %s", cerere.id, cerere.status)
    return cerere


def verifica_tranzitia(curent: str, nou: str) -> None:
    if not TRANZITII[curent]:
        raise TranzitieInvalida(f"Cererea e deja „{curent}” și nu se mai schimbă.")
    if nou != curent and nou not in TRANZITII[curent]:
        raise TranzitieInvalida(f"Tranziția „{curent}” → „{nou}” nu e permisă.")


def cu_schimbarea(cerere: Cerere, schimbare: ActualizareCerere, ora: datetime) -> Cerere:
    """Cererea după PATCH (funcție pură). Câmpurile lipsă rămân cum erau."""
    status = schimbare.status or cerere.status
    verifica_tranzitia(cerere.status, status)
    pret = schimbare.pret_final_eur if schimbare.pret_final_eur is not None else cerere.pret_final_eur
    if status == "aprobata" and pret is None:
        raise DateInvalide("Aprobarea cere `pret_final_eur`.")
    actualizari: dict[str, object] = {"status": status, "pret_final_eur": pret}
    if schimbare.talent_alternativ_id is not None:
        alternativ = cere_talent(schimbare.talent_alternativ_id)
        if alternativ.id == cerere.talent_id:
            raise DateInvalide("Alternativa trebuie să fie alt talent decât cel cerut.")
        actualizari |= {"talent_alternativ_id": alternativ.id, "talent_alternativ_nume": alternativ.nume}
    if schimbare.nota_agentie is not None:
        actualizari["nota_agentie"] = schimbare.nota_agentie
    if status != cerere.status:
        actualizari["istoric"] = [*cerere.istoric, SchimbareStatus(status=status, ora=ora)]
    return cerere.model_copy(update=actualizari)


# --- Statistici ---


def nivel_final(cerere: Cerere) -> str | None:
    """Nivelul talentului care face campania: alternativa, dacă agenția a propus una."""
    talent = talent_din_catalog(cerere.talent_alternativ_id or cerere.talent_id)
    return talent.nivel if talent else None


def pret_pe_nivel(nivel: str, cereri: list[Cerere]) -> PretNivel:
    preturi = [
        c.pret_final_eur
        for c in cereri
        if c.status == "aprobata" and c.pret_final_eur is not None and nivel_final(c) == nivel
    ]
    media = round(mean(preturi), 2) if preturi else None
    mijloc = mijloc_plaja(nivel)
    return PretNivel(
        nivel=nivel,
        cereri_aprobate=len(preturi),
        media_pret_aprobat_eur=media,
        mijloc_plaja_estimata_eur=mijloc,
        raport_real_estimat=round(media / mijloc, 2) if media is not None and mijloc else None,
    )


def top_talente(cereri: list[Cerere]) -> list[TalentCerut]:
    numarate = Counter(c.talent_id for c in cereri)
    nume = {c.talent_id: c.talent_nume for c in cereri}
    primele = sorted(numarate.items(), key=lambda x: (-x[1], nume[x[0]]))[:TOP_TALENTE]
    return [TalentCerut(talent_id=t, nume=nume[t], cereri=n) for t, n in primele]


def statistici(cereri: list[Cerere]) -> StatisticiCereri:
    """Funcție pură, pe lista cererilor."""
    pipeline = [c for c in cereri if c.status in IN_PIPELINE]
    bugete = [c.brand.buget_eur for c in pipeline if c.brand.buget_eur is not None]
    return StatisticiCereri(
        cereri_noi=sum(c.status == "noua" for c in cereri),
        valoare_pipeline_eur=sum(bugete),
        cereri_pipeline_fara_buget=len(pipeline) - len(bugete),
        top_talente_cerute=top_talente(cereri),
        pret_real_vs_estimat=[pret_pe_nivel(n, cereri) for n in vocabular.niveluri()],
    )


def statistici_curente() -> StatisticiCereri:
    return statistici(stocare_cereri.citeste())
