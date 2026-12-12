"""Fluxul /idei: candidați din audio → Claude alege și scrie → aliniere la beat → salvare."""

import logging

from app.models.idei import Fragment, Idee, IdeeSalvata, IdeiCerere, IdeiRaspuns, RaspunsClaude
from app.services import stocare
from app.services.aliniere import aliniaza_idee, beaturi_relative
from app.services.claude import EroareClaude, cere_structurat
from app.services.fragment import candidati_fragment
from app.services.prompturi import SISTEM, construieste_mesaj

log = logging.getLogger(__name__)

NUMAR_IDEI = 3


def propune_idei(cerere: IdeiCerere) -> IdeiRaspuns:
    analiza = stocare.citeste_analiza(cerere.piesa_id)
    versuri = stocare.citeste_versuri(cerere.piesa_id)
    candidati = candidati_fragment(analiza, cerere.durata)

    mesaj = construieste_mesaj(versuri, candidati, analiza.durata, cerere.durata, cerere.stil, cerere.brand)
    raspuns = cere_structurat(SISTEM, mesaj, RaspunsClaude)
    if len(raspuns.idei) < NUMAR_IDEI:
        raise EroareClaude(f"Claude a trimis {len(raspuns.idei)} idei în loc de {NUMAR_IDEI}.")

    ales = alege_candidat(raspuns.candidat_ales, len(candidati))
    fragment = Fragment(start=candidati[ales].start, final=candidati[ales].final, motiv=raspuns.motiv_fragment)
    beaturi = beaturi_relative(analiza.beaturi, fragment.start, fragment.final)

    idei = [
        Idee(idee_id=stocare.genereaza_id("i"), **aliniaza_idee(idee, beaturi, cerere.durata).model_dump())
        for idee in raspuns.idei[:NUMAR_IDEI]
    ]
    for idee in idei:
        stocare.salveaza_idee(
            IdeeSalvata(
                idee=idee,
                piesa_id=cerere.piesa_id,
                durata=cerere.durata,
                stil=cerere.stil,
                fragment=fragment,
                brand=cerere.brand,
            )
        )
    log.info("Idei pentru %s: %s", cerere.piesa_id, [i.idee_id for i in idei])
    return IdeiRaspuns(piesa_id=cerere.piesa_id, durata=cerere.durata, stil=cerere.stil, fragment=fragment, idei=idei)


def alege_candidat(numar: int, total: int) -> int:
    """Numărul ales de Claude (de la 1) devine index; dacă e invalid, luăm primul candidat."""
    if 1 <= numar <= total:
        return numar - 1
    log.warning("Candidat invalid de la Claude (%s din %s); folosesc primul.", numar, total)
    return 0
