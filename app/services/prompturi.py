"""Rețetele de prompt pentru idei: o bază comună și câte o rețetă pe stil."""

from app.models.idei import Brand, CandidatFragment, Stil

SISTEM = """Ești regizor de clipuri scurte verticale (9:16) pentru TikTok și Instagram Reels.
Lucrezi pentru un label muzical care vrea să lanseze o piesă nouă prin clipuri de tip poveste.
Primești versurile piesei, câteva fragmente candidate din piesă și stilul cerut.

Reguli obligatorii:
- Personajele sunt INVENTATE. Nu descrie și nu numi persoane reale, vedete sau artistul piesei.
- `personaj` e o descriere fizică detaliată și constantă (vârstă, înfățișare, păr, haine, decor),
  ca același om să poată fi generat identic în toate cadrele.
- Fiecare `descriere` de cadru e o scenă vizuală concretă, filmabilă: cine, ce face, unde, încadrare, lumină.
- Timpii sunt în secunde, relativi la începutul clipului: cadrele încep la 0, se termină la durata clipului,
  sunt consecutive și fără goluri.
- Textul de pe ecran e scurt (maximum 8–10 cuvinte), în limba versurilor.
- Fără conținut ofensator, violent sau sexual explicit.
- Scrie exact 3 idei diferite între ele (situații, personaje, emoții diferite)."""

RETETE: dict[Stil, str] = {
    "cinematic": """Stil: CINEMATIC, un mini-film cu personaj.
- Poveste în trei acte: început (situația) → tensiune (conflictul sau dorul) → eliberare exact când intră refrenul.
- Cadre de 4–5 secunde, compoziție de film, lumină atmosferică, mișcări lente de cameră.
- Primul text e un HOOK: apare la 0 s, stă ~2 s, maximum 6 cuvinte, o frază care oprește scroll-ul
  (curiozitate sau emoție, nu descrierea scenei).
- În rest, text minim: cel mult încă un text discret, doar dacă întărește povestea.""",
    "ugc": """Stil: UGC, pare filmat cu telefonul de un om obișnuit.
- O situație în care se regăsește oricine (relații, prieteni, școală, job, familie, momente stânjenitoare).
- Cadre de 1–3 secunde, tăieturi rapide, cameră ținută în mână, selfie sau POV, lumină obișnuită.
- Gluma sau emoția stă în TEXTUL MARE de pe ecran: un text principal de tip „POV: …” la început,
  plus 2–4 texte scurte care duc povestea până la refren; fiecare text stă pe ecran 2–4 secunde.""",
}

REGULA_BRAND = """Brand partener: {nume}. {descriere}
- Produsul apare NATURAL în 1–2 cadre, ca parte din poveste (în mâna personajului, pe masă, în decor).
- Nu e reclamă: fără slogan, fără prezentarea produsului, fără text de vânzare pe ecran.
- Fața artistului nu apare niciodată."""


def construieste_mesaj(
    versuri: str,
    candidati: list[CandidatFragment],
    durata_piesa: float,
    durata: int,
    stil: Stil,
    brand: Brand | None,
) -> str:
    parti = [
        RETETE[stil],
        f"Durata clipului: {durata} secunde.",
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
    linii = ["Fragmente candidate (energia medie e între 0 și 1):"]
    for numar, c in enumerate(candidati, start=1):
        pozitie = f"{c.start / durata_piesa:.0%}–{c.final / durata_piesa:.0%} din piesă"
        linii.append(f"{numar}. {c.start:.1f}–{c.final:.1f} s ({pozitie}), energie {c.energie_medie:.2f}")
    return "\n".join(linii)
