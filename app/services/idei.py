"""Fluxul /idei: candidați din audio → Claude alege și scrie → aliniere la beat → salvare."""

import logging

from app.models.idei import (
    CandidatFragment,
    Fragment,
    Idee,
    IdeeClaude,
    IdeeSalvata,
    IdeiCerere,
    IdeiRaspuns,
    RaspunsClaude,
    TextEcran,
)
from app.services import stocare
from app.services.aliniere import aliniaza_idee, beaturi_relative
from app.services.claude import EroareClaude, cere_structurat
from app.services.fragment import candidati_fragment
from app.services.prompturi import SISTEM, construieste_mesaj

log = logging.getLogger(__name__)

NUMAR_IDEI = 3
DURATA_TITLU_FINAL = 2.5  # secunde, la teaser_film


def propune_idei(cerere: IdeiCerere) -> IdeiRaspuns:
    analiza = stocare.citeste_analiza(cerere.piesa_id)
    versuri = stocare.citeste_versuri(cerere.piesa_id)
    titlu = stocare.citeste_titlu(cerere.piesa_id)
    candidati = candidati_fragment(analiza, cerere.durata)

    mesaj = construieste_mesaj(versuri, titlu, candidati, analiza.durata, cerere.durata, cerere.format, cerere.brand)
    raspuns = cere_structurat(SISTEM, mesaj, RaspunsClaude)
    if len(raspuns.idei) < NUMAR_IDEI:
        raise EroareClaude(f"Claude a trimis {len(raspuns.idei)} idei în loc de {NUMAR_IDEI}.")

    fragment = fragment_ales(candidati[alege_candidat(raspuns.candidat_ales, len(candidati))], raspuns.motiv_fragment)
    beaturi = beaturi_relative(analiza.beaturi, fragment.start, fragment.final)

    idei = []
    for idee in raspuns.idei[:NUMAR_IDEI]:
        if cerere.format == "teaser_film" and titlu:
            idee = cu_titlu_final(idee, titlu, cerere.durata)
        idei.append(Idee(idee_id=stocare.genereaza_id("i"), **aliniaza_idee(idee, beaturi, cerere.durata).model_dump()))

    for idee in idei:
        stocare.salveaza_idee(
            IdeeSalvata(
                idee=idee,
                piesa_id=cerere.piesa_id,
                durata=cerere.durata,
                format=cerere.format,
                fragment=fragment,
                brand=cerere.brand,
            )
        )
    log.info("Idei %s pentru %s: %s", cerere.format, cerere.piesa_id, [i.idee_id for i in idei])
    return IdeiRaspuns(
        piesa_id=cerere.piesa_id, durata=cerere.durata, format=cerere.format, fragment=fragment, idei=idei
    )


def fragment_ales(candidat: CandidatFragment, motiv: str) -> Fragment:
    return Fragment(start=candidat.start, final=candidat.final, motiv=motiv, moment_cheie=candidat.moment_cheie)


def cu_titlu_final(idee: IdeeClaude, titlu: str, durata: float) -> IdeeClaude:
    """Teaserul se încheie cu titlul piesei; îl adăugăm dacă ultimul text nu e deja titlul."""
    ultimul = max(idee.text_ecran, key=lambda t: t.de_la, default=None)
    if ultimul and ultimul.text.strip(" „”\"'.").casefold() == titlu.casefold():
        return idee
    titlu_final = TextEcran(de_la=durata - DURATA_TITLU_FINAL, pana_la=durata, text=titlu)
    return idee.model_copy(update={"text_ecran": [*idee.text_ecran, titlu_final]})


def alege_candidat(numar: int, total: int) -> int:
    """Numărul ales de Claude (de la 1) devine index; dacă e invalid, luăm primul candidat."""
    if 1 <= numar <= total:
        return numar - 1
    log.warning("Candidat invalid de la Claude (%s din %s); folosesc primul.", numar, total)
    return 0
