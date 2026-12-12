"""Rețetele de prompt pentru idei: reguli comune + câte o rețetă pe format.

Toate formatele au aspect cinematic de film; diferă doar tipul de poveste.
"""

from app.models.idei import Brand, CandidatFragment, Format

SISTEM = """Ești regizor de clipuri scurte verticale (9:16) pentru TikTok și Instagram Reels, cu aspect cinematic de film.
Lucrezi pentru un label muzical care lansează o piesă nouă. Primești versurile reale, titlul piesei,
câteva fragmente candidate din piesă și formatul cerut. Fiecare cadru va deveni un plan video scurt.

Reguli comune, obligatorii:
- HOOK în primele 2 secunde: primul text apare la 0 s și oprește scroll-ul.
- Povestea pornește din versurile reale: folosește imaginile, situațiile și emoția lor concretă.
- Momentul-cheie al poveștii (eliberarea, poanta, schimbarea) cade exact pe momentul-cheie al fragmentului
  (refrenul sau drop-ul), dat în secunde de la începutul clipului.
- Personajele sunt INVENTATE. Nu descrie și nu numi persoane reale, vedete sau artistul piesei.
- Nu râdem niciodată de artist sau de piesă.
- `personaj` e o descriere fizică detaliată și constantă (vârstă, înfățișare, păr, haine, decor),
  ca același om să poată fi generat identic în toate cadrele.
- Fiecare cadru are:
  - `descriere`: imaginea de start a planului, concretă și filmabilă (cine, unde, încadrare, lumină);
  - `miscare`: mișcarea camerei și acțiunea personajului în acel plan, o frază scurtă
    (ex.: „travelling lent spre fața ei, ea întoarce capul spre fereastră”).
- Timpii sunt în secunde, relativi la începutul clipului: cadrele încep la 0, se termină la durata clipului,
  sunt consecutive și fără goluri.
- Textul de pe ecran e scurt (maximum 8–10 cuvinte), în limba versurilor.
- Fără conținut ofensator, violent sau sexual explicit.
- Scrie exact 3 idei diferite între ele (situații, personaje, emoții diferite)."""

RETETE: dict[Format, str] = {
    "mini_film": """Format: MINI-FILM, poveste cu personaj, legată de sensul versurilor.
- Trei acte: început (situația) → tensiune (conflictul, dorul) → eliberare pe refren.
- Cadre de 4–5 secunde, mișcări de cameră lente.
- Hook-ul: maximum 6 cuvinte, curiozitate sau emoție (nu descrierea scenei). În rest, cel mult încă un text discret.""",
    "teaser_film": """Format: TEASER DE FILM, ca un trailer.
- Replici scurte pe ecran, în stil trailer („Într-o lume în care…”, „Într-o singură noapte…”), 3–5 texte.
- Tăieturi pe beat, cadre de 2–4 secunde, tensiune care crește spre refren.
- Ultimul text, în ultimele 2–3 secunde, e EXACT titlul piesei.""",
    "pov": """Format: POV, o situație în care se regăsește oricine (relații, prieteni, familie, job, școală).
- Text POV mare la început („POV: …”), apoi 1–3 texte scurte care duc povestea.
- Emoția sau poanta vine pe refren.
- Cadre de 1–3 secunde, unghiuri subiective (prin ochii personajului), dar cu aspect de film.""",
    "dans_tranzitie": """Format: DANS ȘI TRANZIȚII, pentru piese ritmate, energie de petrecere.
- Personajul schimbă locul, outfit-ul sau cadrul pe fiecare beat (aceeași persoană, alt decor sau alte haine).
- Cadre scurte, de 1–2 secunde, mișcare de dans sau gest pe beat în fiecare plan.
- Text puțin: hook-ul la început și cel mult un text pe drop.""",
    "contrast_amuzant": """Format: CONTRAST AMUZANT, o piesă dramatică sau romantică peste o situație banală sau absurdă.
- Gluma stă în situație și în text, NU în expresia personajului: personajul joacă serios, ca într-o dramă.
- Hook-ul pregătește situația; punchline-ul (textul cu poanta) cade pe refren.
- Cadre de 1–3 secunde. Nu râzi de artist sau de piesă: râzi de situație.""",
}

REGULA_BRAND = """Brand partener: {nume}. {descriere}
- Produsul apare NATURAL în 1–2 cadre, ca parte din poveste (în mâna personajului, pe masă, în decor).
- Nu e reclamă: fără slogan, fără prezentarea produsului, fără text de vânzare pe ecran.
- Fața artistului nu apare niciodată."""


def construieste_mesaj(
    versuri: str,
    titlu: str,
    candidati: list[CandidatFragment],
    durata_piesa: float,
    durata: int,
    format: Format,
    brand: Brand | None,
) -> str:
    parti = [
        RETETE[format],
        f"Piesa: „{titlu or 'fără titlu'}”. Durata clipului: {durata} secunde.",
        _descrie_candidati(candidati, durata_piesa),
        "Alege candidatul cel mai potrivit pentru un hook (ideal refrenul sau drop-ul, judecând după "
        "poziția în piesă, energie și structura versurilor). Pune numărul lui în `candidat_ales` și "
        "explică într-o singură propoziție scurtă, în română, în `motiv_fragment`.",
    ]
    if brand:
        parti.append(REGULA_BRAND.format(nume=brand.nume, descriere=brand.descriere).strip())
    parti.append(f"Versurile piesei:\n<versuri>\n{versuri}\n</versuri>")
    return "\n\n".join(parti)


def _descrie_candidati(candidati: list[CandidatFragment], durata_piesa: float) -> str:
    linii = ["Fragmente candidate (energia medie e între 0 și 1; momentul-cheie = cel mai mare salt de energie):"]
    for numar, c in enumerate(candidati, start=1):
        pozitie = f"{c.start / durata_piesa:.0%}–{c.final / durata_piesa:.0%} din piesă"
        linii.append(
            f"{numar}. {c.start:.1f}–{c.final:.1f} s ({pozitie}), energie {c.energie_medie:.2f}, "
            f"momentul-cheie la {c.moment_cheie:.1f} s de la începutul clipului"
        )
    return "\n".join(linii)
