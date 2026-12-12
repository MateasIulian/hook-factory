"""Fluxul /potrivire-talente: profilul brandului → filtre și scor → top → explicații → reach → răspuns.

Nu cade niciodată din cauza lui Claude: profilul și explicațiile au fallback, iar `generat_de` spune ce s-a folosit.
"""

import logging
import time

from app.models.talente import (
    ExplicatieTalent,
    PotrivireCerere,
    PublicComparat,
    RaspunsPotrivire,
    Recomandare,
    ValoareEstimata,
)
from app.services.talente.apel_claude import Termen
from app.services.talente.calitate import (
    calitate_potrivire,
    motiv_calitate,
    nota_catalog,
)
from app.services.talente.catalog import catalog
from app.services.talente.config import BUGET_TOTAL_S
from app.services.talente.explicatii import explica
from app.services.talente.profil_brand import profileaza
from app.services.talente.reach import estimeaza_reach, ordoneaza
from app.services.talente.scorare import Criterii, Evaluare, alege_top, evalueaza

log = logging.getLogger(__name__)


def potriveste(cerere: PotrivireCerere) -> RaspunsPotrivire:
    start = time.monotonic()
    termen = Termen(BUGET_TOTAL_S)
    profil = profileaza(cerere, termen, cerere.reimprospateaza)
    evaluari, excluse = evalueaza(Criterii.din_brand(cerere, profil), catalog().talente)
    top = alege_top(evaluari, cerere.limita, cerere.buget_eur)
    explicatii, generat_explicatii = explica(cerere, profil, top, termen, cerere.reimprospateaza)

    generat = "claude" if profil.generat_de == "claude" and generat_explicatii == "claude" else "fallback"
    durata_ms = int((time.monotonic() - start) * 1000)
    log.info(
        "Potrivire %s: %s, %d excluse, %s, %d ms",
        cerere.nume, [(e.talent.id, round(e.scor)) for e in top], len(excluse), generat, durata_ms,
    )
    recomandari = ordoneaza([recomandare(e, explicatii[e.talent.id], cerere) for e in top], cerere.ordonare)
    return RaspunsPotrivire(
        profil_brand=profil,
        recomandari=recomandari,
        excluse=excluse,
        generat_de=generat,
        durata_ms=durata_ms,
        nota_catalog=nota_catalog(recomandari),
    )


def recomandare(evaluare: Evaluare, explicatie: ExplicatieTalent, brand: PotrivireCerere) -> Recomandare:
    talent = evaluare.talent
    return Recomandare(
        talent_id=talent.id,
        nume=talent.nume,
        nivel=talent.nivel,
        scor=round(evaluare.scor),
        scor_detaliat=evaluare.scor_detaliat,
        componente_neutre=evaluare.componente_neutre,
        valori_comune=[ValoareEstimata(valoare=v) for v in evaluare.valori_comune],
        public=PublicComparat(
            talent=talent.public_estimat.varsta,
            brand=brand.public_tinta.text() if brand.public_tinta else None,
        ),
        motiv=explicatie.motiv,
        concept_campanie=explicatie.concept_campanie,
        plaja_pret=evaluare.plaja,
        in_buget=evaluare.in_buget,
        riscuri=evaluare.riscuri,
        reach=estimeaza_reach(talent, brand.nr_livrabile, brand.platforme_dorite),
        calitate_potrivire=calitate_potrivire(round(evaluare.scor)),
        motiv_calitate=motiv_calitate(evaluare),
    )
