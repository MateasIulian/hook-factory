"""Regulile tăieturilor (12.12, după primele două filme), aplicate după alinierea la beat:

1. La formatele cinematice (`FORMATE_FARA_REPETITII`), fiecare plan apare într-o singură tăietură.
   La celelalte, un plan poate reveni, dar niciodată cu același moment (vezi `clip.momente_in_plan`).
2. Tăieturile cad pe beat; singura tranziție lină e fade-ul final (în preset).
3. Nicio tăietură nu depășește `MAX_TAIETURA` secunde.
4. La formatele cinematice, fiecare text stă în tăietura planului peste care a fost scris.
5. Titlul piesei apare la final, la toate formatele.

Dacă planurile nu pot acoperi tot clipul fără să depășească `MAX_TAIETURA`, imaginea se termină mai devreme,
cu fade spre negru, iar titlul rămâne pe negru până la final.
"""

import logging
import math

from app.models.idei import Cadru, Format, IdeeClaude, TextEcran

log = logging.getLogger(__name__)

FORMATE_FARA_REPETITII: frozenset[str] = frozenset({"mini_film", "teaser_film", "ugc"})
MAX_TAIETURA = 5.0  # secunde
TOLERANTA_TAIETURA = 0.05  # „5 s” la rotunjire: 12 beat-uri la 143,6 BPM au 5,01 s
MIN_TAIETURA = 1.5
MIN_TEXT = 1.0  # sub atât, un text nu mai apucă să fie citit
DURATA_TITLU = 2.5
TITLU_PESTE_IMAGINE = 1.0  # titlul apare cu cel puțin atât înainte să se termine imaginea
TOLERANTA_MOMENT = 0.5  # tăieturile lipite de beat pot începe puțin după momentul-cheie

# Costurile alegerii granițelor (programare dinamică pe beat-uri).
GREUTATE_CHEIE = 20.0  # tăietura-cheie începe pe momentul-cheie (pătratul abaterii, în secunde)
GREUTATE_ORIGINAL = 0.2  # granițele rămân aproape de cele scrise de regizor
GREUTATE_EGAL = 0.5  # tăieturi de lungimi apropiate
GREUTATE_NEGRU = 6.0  # pe secundă de final negru (imaginea se termină înainte de clip)


def fara_repetitii(format: Format) -> bool:
    return format in FORMATE_FARA_REPETITII


def plan_la_moment(cadre: list[Cadru], moment: float | None) -> int | None:
    """Planul tăieturii în care cade `moment`. Tăieturile sunt lipite de beat, deci momentul poate cădea
    cu puțin înaintea tăieturii care îl ilustrează (toleranță `TOLERANTA_MOMENT`)."""
    if moment is None:
        return None
    aproape = [c for c in cadre if abs(c.de_la - moment) < TOLERANTA_MOMENT]
    if aproape:
        return min(aproape, key=lambda c: abs(c.de_la - moment)).plan
    return next((c.plan for c in cadre if c.de_la <= moment < c.pana_la), None)


def aplica_reguli(
    idee: IdeeClaude,
    format: Format,
    beaturi: list[float],
    durata: float,
    moment_cheie: float | None,
    titlu: str,
    maxime_plan: dict[int, float] | None = None,
    max_taietura: float = MAX_TAIETURA,
) -> IdeeClaude:
    """Regulile 1, 3, 4 și 5 pe o idee deja aliniată la beat. Idempotentă.

    `maxime_plan`: cât video există pe plan (la remontajul unui film deja generat).
    `max_taietura`: lungimea maximă a unei tăieturi (5 s; clipul erou acceptă 12 beat-uri, ~5,1 s)."""
    if fara_repetitii(format):
        cadre = taieturi_unice(idee.cadre, beaturi, durata, moment_cheie, maxime_plan or {}, max_taietura)
        texte = texte_pe_taieturi(idee.text_ecran, idee.cadre, cadre, titlu)
    else:
        cadre = imparte_lungi(idee.cadre, beaturi, max_taietura)
        texte = list(idee.text_ecran)
    if format == "ugc":
        texte = texte_ugc(texte, titlu, durata)
    elif titlu:
        texte = cu_titlu(texte, titlu, durata, cadre[-1].pana_la, beaturi)
    return idee.model_copy(update={"cadre": cadre, "text_ecran": texte})


DURATA_TITLU_UGC = 2.0  # la ugc, titlul apare doar în ultimele 2 s


def texte_ugc(texte: list[TextEcran], titlu: str, durata: float) -> list[TextEcran]:
    """La ugc: un singur hook, de la 0 până apare titlul, iar titlul („Artist – Titlu”) exact în ultimele 2 s."""
    final = round(durata - DURATA_TITLU_UGC, 3)
    hook = next((t for t in sorted(texte, key=lambda t: t.de_la) if not este_titlu(t.text, titlu)), None)
    rezultat = [TextEcran(de_la=0.0, pana_la=final, text=hook.text)] if hook else []
    if titlu:
        rezultat.append(TextEcran(de_la=final, pana_la=float(durata), text=titlu))
    return rezultat


def taieturi_unice(
    cadre: list[Cadru],
    beaturi: list[float],
    durata: float,
    moment_cheie: float | None,
    maxime_plan: dict[int, float],
    max_taietura: float = MAX_TAIETURA,
) -> list[Cadru]:
    """O singură tăietură pe plan, în ordinea primei apariții, cu granițele pe beat (regulile 1 și 3)."""
    ordonate = sorted(cadre, key=lambda c: c.de_la)
    primele: dict[int, float] = {}
    for c in ordonate:
        primele.setdefault(c.plan, c.de_la)
    ordine = list(primele)
    cheie = plan_la_moment(ordonate, moment_cheie)
    start_cheie = (ordine.index(cheie), moment_cheie) if cheie in ordine and moment_cheie is not None else None
    maxime = [min(max_taietura + TOLERANTA_TAIETURA, maxime_plan.get(p, math.inf)) for p in ordine]
    if _deja_valide(ordonate, beaturi, durata, maxime):
        return ordonate

    limite = limite_pe_beat(len(ordine), beaturi, durata, maxime, [primele[p] for p in ordine], start_cheie, max_taietura)
    if limite is None:
        log.warning("Nu găsesc granițe pe beat pentru %d planuri în %.1f s; le împart egal.", len(ordine), durata)
        pas = min(max_taietura, durata / len(ordine))
        limite = [round(i * pas, 3) for i in range(len(ordine) + 1)]
    return [
        Cadru(de_la=a, pana_la=b, plan=p)
        for p, a, b in zip(ordine, limite[:-1], limite[1:], strict=True)
    ]


def _deja_valide(cadre: list[Cadru], beaturi: list[float], durata: float, maxime: list[float]) -> bool:
    """Tăieturile respectă deja regulile 1 și 3: un plan o dată, consecutive de la 0, pe beat, lungimi permise."""
    pe_beat = {round(b, 3) for b in beaturi}
    return (
        len({c.plan for c in cadre}) == len(cadre)
        and cadre[0].de_la == 0
        and cadre[-1].pana_la <= durata
        and all(a.pana_la == b.de_la and round(a.pana_la, 3) in pe_beat for a, b in zip(cadre, cadre[1:]))
        and all(MIN_TAIETURA <= c.pana_la - c.de_la <= m for c, m in zip(cadre, maxime))
    )


def limite_pe_beat(
    numar: int,
    beaturi: list[float],
    durata: float,
    maxime: list[float],
    originale: list[float],
    start_cheie: tuple[int, float] | None,
    max_taietura: float = MAX_TAIETURA,
) -> list[float] | None:
    """Granițele a `numar` tăieturi consecutive de la 0 (numar + 1 valori), alese prin programare dinamică:
    granițele interioare pe beat, fiecare tăietură între MIN_TAIETURA și maximul ei, aproape de granițele
    originale, de lungimi apropiate, iar tăietura-cheie începe cât mai aproape de momentul-cheie.
    Ultima se termină la `durata` sau, dacă nu încape, mai devreme (final negru, penalizat).
    None dacă nu există nicio soluție."""
    ideal = min(max_taietura, durata / numar)
    puncte = [0.0, *sorted({round(b, 3) for b in beaturi if MIN_TAIETURA <= b <= durata - MIN_TAIETURA})]

    def cost_start(i: int, t: float) -> float:
        cost = GREUTATE_ORIGINAL * (t - originale[i]) ** 2 if i else 0.0
        if start_cheie and start_cheie[0] == i:
            cost += GREUTATE_CHEIE * (t - start_cheie[1]) ** 2
        return cost

    def cost_lungime(lungime: float) -> float:
        return GREUTATE_EGAL * (lungime - ideal) ** 2

    # cost[i][j]: cele mai bune primele i tăieturi, a i-a terminându-se în puncte[j] (i = 0: doar puncte[0] = 0)
    cost = [[math.inf] * len(puncte) for _ in range(numar)]
    inapoi = [[0] * len(puncte) for _ in range(numar)]
    cost[0][0] = cost_start(0, 0.0)
    for i in range(1, numar):
        for j, t in enumerate(puncte):
            for k in range(j):
                lungime = t - puncte[k]
                if cost[i - 1][k] == math.inf or not MIN_TAIETURA <= lungime <= maxime[i - 1]:
                    continue
                total = cost[i - 1][k] + cost_lungime(lungime) + cost_start(i, t)
                if total < cost[i][j]:
                    cost[i][j], inapoi[i][j] = total, k

    cel_mai_bun: tuple[float, int, float] | None = None
    for k, t in enumerate(puncte):
        sfarsit = min(float(durata), t + min(maxime[-1], max_taietura))  # finalul nu e pe beat: fără toleranță
        if cost[numar - 1][k] == math.inf or sfarsit - t < MIN_TAIETURA:
            continue
        total = cost[numar - 1][k] + cost_lungime(sfarsit - t) + GREUTATE_NEGRU * (durata - sfarsit)
        if cel_mai_bun is None or total < cel_mai_bun[0]:
            cel_mai_bun = (total, k, sfarsit)
    if cel_mai_bun is None:
        return None

    _, k, sfarsit = cel_mai_bun
    limite = [round(sfarsit, 3)]
    for i in range(numar - 1, 0, -1):
        limite.append(puncte[k])
        k = inapoi[i][k]
    limite.append(0.0)
    return limite[::-1]


def imparte_lungi(cadre: list[Cadru], beaturi: list[float], max_taietura: float = MAX_TAIETURA) -> list[Cadru]:
    """Tăieturile mai lungi de `max_taietura` se împart pe beat (același plan, alte momente din el)."""
    rezultat: list[Cadru] = []
    for cadru in sorted(cadre, key=lambda c: c.de_la):
        rezultat += _imparte(cadru, beaturi, max_taietura)
    return rezultat


def _imparte(cadru: Cadru, beaturi: list[float], max_taietura: float) -> list[Cadru]:
    if cadru.pana_la - cadru.de_la <= max_taietura + TOLERANTA_TAIETURA:
        return [cadru]
    mijloc = (cadru.de_la + cadru.pana_la) / 2
    posibile = [b for b in beaturi if cadru.de_la + MIN_TAIETURA <= b <= cadru.pana_la - MIN_TAIETURA]
    taietura = round(min(posibile, key=lambda b: abs(b - mijloc)) if posibile else mijloc, 3)
    return [
        *_imparte(cadru.model_copy(update={"pana_la": taietura}), beaturi, max_taietura),
        *_imparte(cadru.model_copy(update={"de_la": taietura}), beaturi, max_taietura),
    ]


def este_titlu(text: str, titlu: str) -> bool:
    return bool(titlu) and text.strip(" „”\"'.…").casefold() == titlu.strip().casefold()


def texte_pe_taieturi(
    texte: list[TextEcran], cadre_vechi: list[Cadru], cadre_noi: list[Cadru], titlu: str
) -> list[TextEcran]:
    """Fiecare text rămâne peste planul peste care a fost scris (cel mai acoperit în `cadre_vechi`),
    în interiorul tăieturii noi a acelui plan, fără să treacă în tăietura următoare (regula 4)."""
    pe_plan = {c.plan: c for c in cadre_noi}
    mutate: list[TextEcran] = []
    for text in texte:
        if este_titlu(text.text, titlu):
            continue  # titlul se pune separat, la final
        taietura = pe_plan.get(_planul_textului(text, cadre_vechi))
        if taietura is None:
            log.warning("Textul „%s” nu are tăietură; îl scot.", text.text)
            continue
        lungime = text.pana_la - text.de_la
        start = text.de_la if taietura.de_la <= text.de_la <= taietura.pana_la - lungime else taietura.de_la
        mutate.append(TextEcran(de_la=round(start, 3), pana_la=round(min(start + lungime, taietura.pana_la), 3), text=text.text))
    return _fara_suprapuneri(sorted(mutate, key=lambda t: t.de_la))


def _planul_textului(text: TextEcran, cadre: list[Cadru]) -> int | None:
    def suprapunere(c: Cadru) -> float:
        return min(c.pana_la, text.pana_la) - max(c.de_la, text.de_la)

    cel_mai_acoperit = max(cadre, key=suprapunere, default=None)
    return cel_mai_acoperit.plan if cel_mai_acoperit else None


def _fara_suprapuneri(texte: list[TextEcran]) -> list[TextEcran]:
    """Un text se oprește când începe următorul; textele rămase prea scurte dispar."""
    rezultat: list[TextEcran] = []
    for text in texte:
        if rezultat and rezultat[-1].pana_la > text.de_la:
            rezultat[-1] = rezultat[-1].model_copy(update={"pana_la": text.de_la})
        rezultat.append(text)
    pastrate = [t for t in rezultat if t.pana_la - t.de_la >= MIN_TEXT]
    for t in rezultat:
        if t not in pastrate:
            log.warning("Textul „%s” a rămas prea scurt (%.1f s); îl scot.", t.text, t.pana_la - t.de_la)
    return pastrate


def cu_titlu(texte: list[TextEcran], titlu: str, durata: float, sfarsit_imagine: float, beaturi: list[float]) -> list[TextEcran]:
    """Titlul piesei e ultimul text, până la final (regula 5). Apare pe beat, cu cel puțin
    TITLU_PESTE_IMAGINE secunde înainte să se termine imaginea; textele de dinainte se opresc la el."""
    tinta = min(durata - DURATA_TITLU, sfarsit_imagine - TITLU_PESTE_IMAGINE)
    aproape = [b for b in beaturi if abs(b - tinta) <= 0.5 and b < durata - MIN_TEXT]
    start = round(min(aproape, key=lambda b: abs(b - tinta)) if aproape else tinta, 3)
    inainte = [
        t.model_copy(update={"pana_la": min(t.pana_la, start)})
        for t in texte
        if not este_titlu(t.text, titlu) and t.de_la < start
    ]
    titlu_final = TextEcran(de_la=start, pana_la=float(durata), text=titlu)
    return _fara_suprapuneri([*sorted(inainte, key=lambda t: t.de_la), titlu_final])
