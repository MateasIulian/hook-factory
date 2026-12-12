"""Fluxul /idei: candidați din audio → Claude alege și scrie → aliniere la beat → salvare."""

import logging

from app.config import setari
from app.models.idei import (
    Brand,
    Cadru,
    CandidatFragment,
    Format,
    Fragment,
    Idee,
    IdeeClaude,
    IdeeSalvata,
    IdeiCerere,
    IdeiRaspuns,
    RaspunsClaude,
    Regie,
)
from app.models.piesa import Vers
from app.services import brand_safety, stocare
from app.services.aliniere import aliniaza_idee, beaturi_relative
from app.services.audio import EroareAudio, tonalitate
from app.services.claude import EroareClaude, cere_structurat
from app.services.fragment import candidat_ales, candidati_fragment, versuri_in_fragment
from app.services.prompturi import construieste_mesaj, sistem_pentru
from app.services.taieturi import aplica_reguli

log = logging.getLogger(__name__)

NUMAR_IDEI = 3
PRAG_POTRIVIRE = 0.5  # cât trebuie să semene versul-cheie scris de Claude cu un vers din fragment
PRAG_VERS = 0.3  # cât din tăietură trebuie să acopere un vers ca să fie „versul ei”
MIN_VERS_S = 1.0  # secunde: sub atât, un rest de vers nu definește tăietura


def propune_idei(cerere: IdeiCerere, concept: str | None = None) -> IdeiRaspuns:
    """Ruta /idei (durata validată de contract: 20 | 40 | 60)."""
    return propune_idei_intern(cerere.piesa_id, cerere.durata, cerere.format, cerere.brand, concept)


def propune_idei_intern(
    piesa_id: str,
    durata: int,
    format: Format,
    brand: Brand | None = None,
    concept: str | None = None,
    start: float | None = None,
    numar_planuri: int | None = None,
    fragment_automat: bool = False,
    indicatii: str = "",
    durata_ugc: int | None = None,
) -> IdeiRaspuns:
    """3 idei noi sau, cu `concept`, o singură idee care păstrează conceptul dat (regenerare, regie dată).

    Intern, durata poate fi orice număr de secunde (ex. 30 s pentru un videoclip regizat de om);
    `start` fixează fragmentul (secunda din piesă), `numar_planuri` fixează numărul de planuri.
    La ugc, clipul are mereu DURATA_UGC secunde și PLANURI_UGC planuri, oricare ar fi durata cerută.
    `fragment_automat`: ignoră startul fixat pentru piesă și alege dintre candidații cu cea mai mare energie.
    `indicatii`: regia omului pentru această cerere (ton, ce să evite), adăugată la mesaj."""
    if format == "ugc":  # durata_ugc: intern, o filmare continuă mai lungă (ex. 15 s), tot dintr-o singură generare
        durata, numar_planuri = durata_ugc or DURATA_UGC, numar_planuri or PLANURI_UGC
    cerere = IdeiCerere.model_construct(piesa_id=piesa_id, durata=durata, format=format, brand=brand)
    regie = regie_implicita(format, durata)
    analiza = stocare.citeste_analiza(cerere.piesa_id)
    titlu = stocare.citeste_titlu(cerere.piesa_id)
    versuri_timp = stocare.citeste_versuri_timp(cerere.piesa_id)
    start_ales = start if start is not None or fragment_automat else stocare.citeste_start_ales(cerere.piesa_id)
    candidati = (
        [candidat_ales(analiza, start_ales, cerere.durata)]
        if start_ales is not None
        else candidati_fragment(analiza, cerere.durata)
    )
    versuri_candidati = [versuri_in_fragment(versuri_timp, c.start, c.final) for c in candidati]

    limita = numar_planuri or max_planuri(cerere.durata)
    numar = 1 if concept else NUMAR_IDEI
    mesaj = construieste_mesaj(
        versuri=stocare.citeste_versuri(cerere.piesa_id),
        titlu=titlu,
        candidati=candidati,
        versuri_candidati=versuri_candidati,
        durata_piesa=analiza.durata,
        durata=cerere.durata,
        format=cerere.format,
        brand=cerere.brand,
        max_planuri=limita,
        planuri_fixe=numar_planuri,
        concept=concept,
        date_audio=descrie_audio(piesa_id, analiza),
        indicatii=indicatii,
    )
    raspuns = cere_structurat(sistem_pentru(cerere.format), mesaj, RaspunsClaude)
    if len(raspuns.idei) < numar:
        raise EroareClaude(f"Claude a trimis {len(raspuns.idei)} idei în loc de {numar}.")

    ales = alege_candidat(raspuns.candidat_ales, len(candidati))
    fragment = fragment_ales(candidati[ales], raspuns.motiv_fragment, versuri_candidati[ales], raspuns.vers_cheie)
    beaturi = beaturi_relative(analiza.beaturi, fragment.start, fragment.final)
    avertizeaza_brand_safety(cerere.piesa_id, fragment)

    idei = []
    for idee in raspuns.idei[:numar]:
        idee = normalizeaza_planuri(aliniaza_idee(idee, beaturi, cerere.durata), limita)  # după aliniere
        # fără repetiții la formatele cinematice, tăieturi de cel mult 5 s, texte pe planul lor, titlul la final
        idee = aplica_reguli(
            idee, cerere.format, beaturi, cerere.durata, fragment.moment_cheie, titlu_final(cerere.piesa_id, cerere.format),
            max_taietura=regie.max_taietura,
        )
        idee = idee.model_copy(update={"cadre": cu_versuri(idee.cadre, fragment.versuri)})
        idei.append(Idee(idee_id=stocare.genereaza_id("i"), **idee.model_dump()))

    note = {n.titlu: n for n in raspuns.autoevaluare}
    for idee in idei:
        stocare.salveaza_idee(
            IdeeSalvata(
                idee=idee,
                piesa_id=cerere.piesa_id,
                durata=cerere.durata,
                format=cerere.format,
                fragment=fragment,
                brand=cerere.brand,
                analiza_piesei=raspuns.analiza_piesei,
                autoevaluare=note.get(idee.titlu),
                regie=regie,
            )
        )
    log.info("Analiza piesei: %s", raspuns.analiza_piesei.model_dump())
    for nota in raspuns.autoevaluare:
        log.info("Autoevaluare „%s”: %s", nota.titlu, nota.model_dump(exclude={"titlu"}))
    log.info("Idei %s pentru %s: %s", cerere.format, cerere.piesa_id, [i.idee_id for i in idei])
    return IdeiRaspuns(
        piesa_id=cerere.piesa_id, durata=cerere.durata, format=cerere.format, fragment=fragment, idei=idei
    )


def reaplica_reguli(salvata: IdeeSalvata, maxime_plan: dict[int, float] | None = None) -> IdeeSalvata:
    """Regulile actuale de tăiere pe o idee salvată (ex. una scrisă înaintea lor), cu versurile reatribuite.

    `maxime_plan`: câte secunde de video are fiecare plan, când filmul e deja generat.
    La un film legat (`regie.inlantuit`), tăieturile rămân exact la capetele cadrelor (acolo se lipesc)."""
    if salvata.regie.inlantuit:
        return salvata
    analiza = stocare.citeste_analiza(salvata.piesa_id)
    fragment = salvata.fragment
    beaturi = beaturi_relative(analiza.beaturi, fragment.start, fragment.final)
    titlu = titlu_final(salvata.piesa_id, salvata.format)
    idee = aplica_reguli(
        salvata.idee, salvata.format, beaturi, salvata.durata, fragment.moment_cheie, titlu, maxime_plan,
        salvata.regie.max_taietura,
    )
    idee = idee.model_copy(update={"cadre": cu_versuri(idee.cadre, fragment.versuri)})
    return salvata.model_copy(update={"idee": idee})


DURATA_UGC = 10  # secunde (decis 12.12, seara): o singură filmare continuă de telefon, cu hook-ul piesei
PLANURI_UGC = 1  # fără montaj de cadre și fără multi-shot


def titlu_final(piesa_id: str, format: Format) -> str:
    """Titlul de la finalul clipului: la ugc „Artist – Titlu”, la celelalte formate doar titlul."""
    return stocare.titlu_cu_artist(piesa_id) if format == "ugc" else stocare.citeste_titlu(piesa_id)


def regie_implicita(format: Format, durata: int = DURATA_UGC) -> Regie:
    """La ugc: personajul după ghidul Magnific (fotografia cu blitz de telefon, apoi foaia lui) și o singură tăietură
    cât tot clipul (filmare continuă); la celelalte formate, regia obișnuită."""
    return Regie(personaj_ghid=True, max_taietura=float(durata)) if format == "ugc" else Regie()


def avertizeaza_brand_safety(piesa_id: str, fragment: Fragment) -> None:
    """Doar avertisment în log, dacă fragmentul ales conține versuri marcate în raportul de brand safety."""
    if raport := brand_safety.citeste(piesa_id):
        for e in brand_safety.in_interval(raport, fragment.start, fragment.final):
            log.warning("Brand safety în fragment (%.1f s): %s, „%s”, %s: %s",
                        e.de_la - fragment.start, e.categorie, e.text, e.nivel, e.motiv)


def descrie_audio(piesa_id: str, analiza) -> str:
    """Datele audio pentru regizor: tempo, energie, tonalitate (indicii despre caracterul piesei)."""
    energie = sum(analiza.energie) / max(len(analiza.energie), 1)
    text = f"tempo {analiza.bpm:.0f} BPM, energie medie {energie:.2f} (0–1)"
    try:
        nota, mod = tonalitate(stocare.cale_audio(piesa_id))
    except EroareAudio:
        return text + "."
    caracter = "de obicei luminoasă" if mod == "major" else "de obicei melancolică sau tensionată"
    return f"{text}, tonalitate estimată {nota} {mod} ({caracter}; e doar un indiciu, decide împreună cu versurile)."


def max_planuri(durata: int) -> int:
    """Câte planuri video are voie un clip: 6 la 20 s, proporțional pentru 40 și 60 s."""
    return max(1, setari().planuri_pe_20s * durata // 20)


def normalizeaza_planuri(idee: IdeeClaude, limita: int) -> IdeeClaude:
    """Cel mult `limita` planuri, toate folosite, numerotate 1..N în ordinea primei apariții.

    Tăieturile spre un plan inexistent sau peste limită sunt redirecționate (modulo),
    iar planurile nefolosite dispar: nu plătim imagini sau video pentru ele."""
    planuri = idee.planuri[:limita]
    if not planuri:
        raise EroareClaude(f"Ideea „{idee.titlu}” nu are planuri.")
    cadre = sorted(idee.cadre, key=lambda c: c.de_la)
    vechi = [(c.plan - 1) % len(planuri) for c in cadre]
    ordine = list(dict.fromkeys(vechi))  # planurile folosite, în ordinea primei apariții
    renumerotate = [c.model_copy(update={"plan": ordine.index(v) + 1}) for c, v in zip(cadre, vechi, strict=True)]
    return idee.model_copy(update={"planuri": [planuri[v] for v in ordine], "cadre": renumerotate})


def fragment_ales(candidat: CandidatFragment, motiv: str, versuri: list[Vers], vers_cheie: str) -> Fragment:
    """Fragmentul ales, cu versurile lui; momentul-cheie trece pe versul-cheie, dacă îl găsim."""
    vers = gaseste_vers(versuri, vers_cheie)
    moment = vers.de_la if vers else candidat.moment_cheie
    return Fragment(start=candidat.start, final=candidat.final, motiv=motiv, moment_cheie=moment, versuri=versuri)


def gaseste_vers(versuri: list[Vers], text: str) -> Vers | None:
    """Versul din fragment care seamănă cel mai mult cu `text` (cuvinte comune), preferând aparițiile întregi."""
    cautate = _cuvinte(text)
    if not cautate:
        return None
    scoruri = [(len(cautate & _cuvinte(v.text)) / len(cautate | _cuvinte(v.text)), v.pana_la - v.de_la, v) for v in versuri]
    scor, _, vers = max(scoruri, key=lambda s: (round(s[0], 2), s[1]), default=(0, 0, None))
    return vers if scor >= PRAG_POTRIVIRE else None


def cu_versuri(cadre: list[Cadru], versuri: list[Vers]) -> list[Cadru]:
    """Fiecare tăietură primește versul care se aude cel mai mult în ea ("" dacă e instrumentală).

    Un vers contează dacă acoperă cel puțin PRAG_VERS din tăietură sau dacă măcar jumătate din el
    (și minimum MIN_VERS_S secunde) se aude în ea: resturile de vers tăiate la margini nu contează."""
    rezultat = []
    for cadru in cadre:
        candidati = []
        for v in versuri:
            suprapunere = min(cadru.pana_la, v.pana_la) - max(cadru.de_la, v.de_la)
            pe_cadru = suprapunere >= PRAG_VERS * (cadru.pana_la - cadru.de_la)
            vers_intreg = suprapunere >= max(0.5 * (v.pana_la - v.de_la), MIN_VERS_S)
            if pe_cadru or vers_intreg:
                candidati.append((suprapunere, v.text))
        rezultat.append(cadru.model_copy(update={"vers": max(candidati)[1] if candidati else ""}))
    return rezultat


def _cuvinte(text: str) -> set[str]:
    return {c.strip(".,!?;:\"'„”…-").casefold() for c in text.split()} - {""}


def alege_candidat(numar: int, total: int) -> int:
    """Numărul ales de Claude (de la 1) devine index; dacă e invalid, luăm primul candidat."""
    if 1 <= numar <= total:
        return numar - 1
    log.warning("Candidat invalid de la Claude (%s din %s); folosesc primul.", numar, total)
    return 0
