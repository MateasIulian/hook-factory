"""Rețetele de prompt pentru idei: reguli comune + câte o rețetă pe format.

Toate formatele au aspect cinematic de film; diferă doar tipul de poveste.
"""

from app.models.idei import Brand, CandidatFragment, Format
from app.models.piesa import Vers

SISTEM = """Ești regizor de clipuri scurte verticale (9:16) pentru TikTok și Instagram Reels, cu aspect cinematic de film.
Lucrezi pentru un label muzical care lansează o piesă nouă. Primești versurile reale, titlul piesei,
câteva fragmente candidate din piesă și formatul cerut.

Clipul se construiește din PLANURI și TĂIETURI:
- `planuri`: planurile video. Fiecare devine un singur video de ~5 secunde (întâi o imagine de storyboard).
  Sunt scumpe, deci puține: respectă numărul maxim de planuri primit.
- `cadre`: tăieturile din montaj, pe beat. Fiecare tăietură arată un moment dintr-un plan (`plan` = numărul lui, de la 1).
  Ritmul rapid vine din montaj: același plan poate apărea în 2–3 tăieturi, din momente diferite ale celor 5 secunde.

Reguli comune, obligatorii:
- HOOK în primele 2 secunde: primul text apare la 0 s și oprește scroll-ul.
- Povestea pornește din versurile reale: folosește imaginile, situațiile și emoția lor concretă.
- Legătura versuri–imagine: primești versurile fiecărui fragment cu timpii lor (secunde de la începutul clipului).
  Fiecare tăietură ilustrează versul care se aude atunci; pe părțile instrumentale, imaginea respiră pe muzică.
- Versul-cheie: alege din fragmentul ales versul-cheie al refrenului și scrie-l în `vers_cheie` EXACT cum apare
  în listă (sau "" dacă fragmentul e instrumental). Momentul-cheie al poveștii (eliberarea, poanta, schimbarea)
  cade exact pe el; fără versuri, cade pe momentul-cheie de energie al fragmentului.
- Personajele sunt INVENTATE. Nu descrie și nu numi persoane reale, vedete sau artistul piesei.
- Nu râdem niciodată de artist sau de piesă.
- `personaj` e o descriere fizică detaliată și constantă (vârstă, înfățișare, păr, haine, decor),
  ca același om să poată fi generat identic în toate cadrele.
- Fiecare plan are:
  - `descriere`: imaginea de start a planului, concretă și filmabilă (cine, unde, încadrare, lumină);
  - `miscare`: o singură acțiune simplă și naturală a personajului (mers, întors capul, râs, luat de mână),
    fără coregrafii complicate, și o singură mișcare mică de cameră, ținută în mână sau pe gimbal
    (ex.: „camera în mână se apropie puțin, ea întoarce încet capul spre fereastră”).
    Mișcare în timp real; slow-motion doar pe planul momentului-cheie. Fără dronă, macara sau efecte.
- Realism de film: haine și locuri credibile, de oraș european; lumină din surse reale vizibile în cadru
  (felinare, neon, soare, ferestre).
- Fiecare plan e folosit în cel puțin o tăietură.
- Timpii tăieturilor sunt în secunde, relativi la începutul clipului: încep la 0, se termină la durata clipului,
  sunt consecutive și fără goluri.
- Textul de pe ecran e scurt (maximum 8–10 cuvinte), în limba versurilor.
- Fără conținut ofensator, violent sau sexual explicit."""

RETETE: dict[Format, str] = {
    "mini_film": """Format: MINI-FILM, poveste cu personaj, legată de sensul versurilor.
- Trei acte: început (situația) → tensiune (conflictul, dorul) → eliberare pe refren.
- 4–5 planuri, câte o tăietură pe plan, tăieturi de 4–5 secunde, mișcări de cameră lente.
- Hook-ul: maximum 6 cuvinte, curiozitate sau emoție (nu descrierea scenei). În rest, cel mult încă un text discret.""",
    "teaser_film": """Format: TEASER DE FILM, ca un trailer.
- Replici scurte pe ecran, în stil trailer („Într-o lume în care…”, „Într-o singură noapte…”), 3–5 texte.
- Tăieturi pe beat, de 2–4 secunde; un plan poate reveni în 1–2 tăieturi. Tensiunea crește spre refren.
- Ultimul text, în ultimele 2–3 secunde, e EXACT titlul piesei.""",
    "pov": """Format: POV, o situație în care se regăsește oricine (relații, prieteni, familie, job, școală).
- Text POV mare la început („POV: …”), apoi 1–3 texte scurte care duc povestea.
- Emoția sau poanta vine pe refren.
- Tăieturi de 1–3 secunde; fiecare plan apare în 2–3 tăieturi, din momente diferite.
  Unghiuri subiective (prin ochii personajului), dar cu aspect de film.""",
    "dans_tranzitie": """Format: DANS ȘI TRANZIȚII, pentru piese ritmate, energie de petrecere.
- Fiecare plan e alt loc, alt outfit sau alt cadru (aceeași persoană), cu mișcare de dans pe tot planul.
- Tăieturi de 1–2 secunde, pe beat; fiecare plan apare în 2–3 tăieturi, alternând locurile.
- Text puțin: hook-ul la început și cel mult un text pe drop.""",
    "contrast_amuzant": """Format: CONTRAST AMUZANT, o piesă dramatică sau romantică peste o situație banală sau absurdă.
- Gluma stă în situație și în text, NU în expresia personajului: personajul joacă serios, ca într-o dramă.
- Hook-ul pregătește situația; punchline-ul (textul cu poanta) cade pe refren.
- Tăieturi de 1–3 secunde; fiecare plan apare în 2–3 tăieturi. Nu râzi de artist sau de piesă: râzi de situație.""",
}

REGULA_BRAND = """Brand partener: {nume}. {descriere}
- Produsul apare NATURAL în 1–2 cadre, ca parte din poveste (în mâna personajului, pe masă, în decor).
- Nu e reclamă: fără slogan, fără prezentarea produsului, fără text de vânzare pe ecran.
- Fața artistului nu apare niciodată."""


CERINTA_IDEI = "Scrie exact 3 idei diferite între ele (situații, personaje, emoții diferite)."
CERINTA_CONCEPT = """Scrie O SINGURĂ idee (lista `idei` are un element) care păstrează exact acest concept,
adaptat pe fragmentul ales, cu momentul-cheie pe versul-cheie:
<concept>
{concept}
</concept>"""


def construieste_mesaj(
    *,
    versuri: str,
    titlu: str,
    candidati: list[CandidatFragment],
    versuri_candidati: list[list[Vers]],
    durata_piesa: float,
    durata: int,
    format: Format,
    brand: Brand | None,
    max_planuri: int,
    concept: str | None = None,
) -> str:
    parti = [
        RETETE[format],
        f"Piesa: „{titlu or 'fără titlu'}”. Durata clipului: {durata} secunde. Maximum {max_planuri} planuri.",
        _descrie_candidati(candidati, versuri_candidati, durata_piesa),
        "Alege candidatul cel mai potrivit pentru un hook (ideal refrenul sau drop-ul, judecând după "
        "versurile lui, poziția în piesă și energie). Pune numărul lui în `candidat_ales` și "
        "explică într-o singură propoziție scurtă, în română, în `motiv_fragment`.",
        CERINTA_CONCEPT.format(concept=concept) if concept else CERINTA_IDEI,
    ]
    if brand:
        parti.append(REGULA_BRAND.format(nume=brand.nume, descriere=brand.descriere).strip())
    parti.append(f"Versurile întregii piese (pentru sens):\n<versuri>\n{versuri}\n</versuri>")
    return "\n\n".join(parti)


def _descrie_candidati(
    candidati: list[CandidatFragment], versuri_candidati: list[list[Vers]], durata_piesa: float
) -> str:
    linii = ["Fragmente candidate (energia medie e între 0 și 1; momentul-cheie de energie = cel mai mare salt):"]
    for numar, (c, versuri) in enumerate(zip(candidati, versuri_candidati, strict=True), start=1):
        pozitie = f"{c.start / durata_piesa:.0%}–{c.final / durata_piesa:.0%} din piesă"
        linii.append(
            f"{numar}. {c.start:.1f}–{c.final:.1f} s ({pozitie}), energie {c.energie_medie:.2f}, "
            f"momentul-cheie de energie la {c.moment_cheie:.1f} s de la începutul clipului"
        )
        linii += [f"   {v.de_la:5.1f}–{v.pana_la:5.1f} s  {v.text}" for v in versuri] or ["   (instrumental, fără versuri)"]
    return "\n".join(linii)
