"""Potrivirea textelor fără diacritice și fără majuscule (vocabulare, teme, interese)."""

import re
import unicodedata


def normalizeaza(text: str) -> str:
    """Fără diacritice și majuscule; `_` și `-` devin spații, spațiile multiple dispar."""
    descompus = unicodedata.normalize("NFKD", text)
    fara_diacritice = "".join(c for c in descompus if not unicodedata.combining(c))
    return " ".join(fara_diacritice.casefold().replace("_", " ").replace("-", " ").split())


def contine(text: str, termen: str) -> bool:
    """`termen` apare în `text` ca expresie întreagă (nu în interiorul altui cuvânt)."""
    cautat = normalizeaza(termen)
    if not cautat:
        return False
    return re.search(rf"(?<!\w){re.escape(cautat)}(?!\w)", normalizeaza(text)) is not None


def doar_permise(valori: list[str], permise: list[str]) -> list[str]:
    """Valorile care există în `permise` (scrise ca acolo), în ordine și fără dubluri."""
    canonice = {normalizeaza(p): p for p in permise}
    gasite = (canonice.get(normalizeaza(v)) for v in valori)
    return list(dict.fromkeys(g for g in gasite if g))


# Denumirile pentru oameni ale codurilor din catalog (categorii, tipuri de conținut, valori), în română.
# Codurile cu același sens au aceeași denumire, ca să nu apară dublate (ex. „Travel” și „travel”).
_ETICHETE = {
    "Artists": "artiști", "videoclipuri_muzicale": "videoclipuri muzicale", "concerte": "concerte",
    "live_performance": "concerte live", "tv": "televiziune", "serie_narativa": "serii narative", "merch": "merch",
    "behind_the_scenes": "culise", "clipuri_scurte": "clipuri scurte", "songwriting": "compoziție",
    "comunitate_fani": "comunitate de fani", "productie_muzicala": "producție muzicală", "beauty": "beauty",
    "Vloggers": "vlogging", "TikTok": "TikTok", "Entertainment": "divertisment", "entertainment": "divertisment",
    "Content Creators": "creatori de conținut", "vlog": "vlog", "lifestyle_zilnic": "viața de zi cu zi",
    "sketch_umor": "sketch-uri de umor", "evenimente": "evenimente", "Travel": "călătorii", "travel": "călătorii",
    "Beauty & Fashion": "beauty și modă", "fashion_beauty": "beauty și modă", "Lifestyle": "lifestyle",
    "Comedians": "comedie", "Actors": "actorie", "stand_up": "stand-up", "podcast": "podcast", "film": "film",
    "Cooking": "gătit", "retete": "rețete", "Sport": "sport", "antrenamente": "antrenamente",
    "Parenting & Family": "familie și parenting", "Celebrities": "celebrități", "familie": "familie",
    "educatie_muzicala": "educație muzicală", "Entrepreneurs": "antreprenoriat",
    "tutoriale_educative": "tutoriale educative", "cursuri": "cursuri",
    # catalogul de 38 (13.12)
    "documentar": "documentare", "istorie_urbana": "istorie urbană", "radio": "radio", "coaching": "coaching",
    "wellness": "wellness", "sport_outdoor": "sport în aer liber", "dans": "dans", "tutoriale_dans": "tutoriale de dans",
    "sport": "sport", "food_review": "recenzii de mâncare", "gaming": "gaming", "auto": "auto",
    "imobiliare": "imobiliare", "lifestyle": "lifestyle", "educatie_financiara": "educație financiară",
    "analize_piata": "analize de piață", "Art": "artă", "arta": "artă", "sneakers_custom": "sneakers personalizați",
    # valorile
    "aventura_calatorie": "aventură și călătorii", "sport_miscare": "sport și mișcare",
    "eleganta_premium": "eleganță premium", "educatie": "educație", "ambitie_succes": "ambiție și succes",
    "traditie_romaneasca": "tradiție românească", "inovatie_tech": "inovație tech",
    "implicare_sociala": "implicare socială",
}
ETICHETE = {normalizeaza(cod): eticheta for cod, eticheta in _ETICHETE.items()}


def eticheta(cod: str) -> str:
    """Denumirea pentru oameni a unui cod: în română unde există, altfel fără `_` și cu litere mici."""
    return ETICHETE.get(normalizeaza(cod), " ".join(cod.replace("_", " ").split()).lower())


def etichete(coduri: list[str] | tuple[str, ...]) -> list[str]:
    """Denumirile codurilor, în ordine, fără dubluri după normalizare (ex. „Travel”, „travel” → „călătorii”)."""
    unice: dict[str, str] = {}
    for text in map(eticheta, coduri):
        unice.setdefault(normalizeaza(text), text)
    return list(unice.values())
