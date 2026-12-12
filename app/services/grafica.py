"""Grafica randată cu Pillow: textul de pe ecran, eticheta „AI” și imaginile placeholder."""

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.models.montaj import StilText

LATIME, INALTIME = 1080, 1920
LATIME_TEXT = 900  # zona sigură: TikTok acoperă marginile cu butoane
PADDING_CUTIE = 22
RAZA_UMBRA = 6

CULORI_PLACEHOLDER = [(52, 73, 94), (142, 68, 73), (39, 103, 102), (110, 84, 148), (160, 110, 50), (60, 90, 140)]


def randeaza_text(text: str, stil: StilText, cale: Path) -> Path:
    """Textul pe mai multe rânduri, centrat, pe fundal transparent: cu contur sau în cutii (stil TikTok)."""
    marime = stil.marime
    randuri = _randuri(text, marime)
    while stil.max_randuri and len(randuri) > stil.max_randuri and marime > 24:  # ex. TikTok: maximum 2 rânduri
        marime -= 4
        randuri = _randuri(text, marime)
    font = ImageFont.truetype(stil.font, marime, index=stil.index_font)
    inaltime_rand = int(marime * 1.3)
    margine = PADDING_CUTIE if stil.fundal else max(stil.contur, RAZA_UMBRA * 2 if stil.umbra else 0)
    imagine = Image.new("RGBA", (LATIME_TEXT, inaltime_rand * len(randuri) + 2 * margine), (0, 0, 0, 0))
    desen = ImageDraw.Draw(imagine)
    for i, rand in enumerate(randuri):
        y = margine + i * inaltime_rand
        if stil.fundal:
            latime = desen.textlength(rand, font=font)
            x0 = max(0, (LATIME_TEXT - latime) / 2 - PADDING_CUTIE)
            x1 = min(LATIME_TEXT - 1, (LATIME_TEXT + latime) / 2 + PADDING_CUTIE)
            desen.rounded_rectangle((x0, y - margine / 2, x1, y + inaltime_rand + margine / 2), radius=18, fill=stil.fundal)
        desen.text(
            (LATIME_TEXT / 2, y + (inaltime_rand - marime) / 2),
            rand,
            font=font,
            fill=(*stil.culoare, 255),
            anchor="ma",
            stroke_width=stil.contur,
            stroke_fill=(0, 0, 0, 230),
        )
    if stil.umbra:
        imagine = cu_umbra(imagine)
    imagine.save(cale)
    return cale


def _randuri(text: str, marime: int) -> list[str]:
    """Rândurile textului: rupturile scrise explicit (\\n) se păstrează, apoi fiecare rând se rupe după lățime."""
    latime = max(10, int(LATIME_TEXT / (marime * 0.55)))
    return [rand for paragraf in text.splitlines() for rand in textwrap.wrap(paragraf, latime)] or [""]


def cu_umbra(imagine: Image.Image) -> Image.Image:
    """Umbră fină: silueta textului, neagră, estompată și ușor coborâtă, sub text."""
    alfa = imagine.getchannel("A").filter(ImageFilter.GaussianBlur(RAZA_UMBRA))
    umbra = Image.new("RGBA", imagine.size, (0, 0, 0, 0))
    umbra.putalpha(alfa.point(lambda a: int(a * 0.75)))
    rezultat = Image.new("RGBA", imagine.size, (0, 0, 0, 0))
    rezultat.alpha_composite(umbra, (0, 3))
    rezultat.alpha_composite(imagine)
    return rezultat


def randeaza_eticheta_ai(cale: Path, font: str) -> Path:
    """Eticheta „AI”: text alb pe dreptunghi rotunjit semitransparent."""
    imagine = Image.new("RGBA", (120, 64), (0, 0, 0, 0))
    desen = ImageDraw.Draw(imagine)
    desen.rounded_rectangle((0, 0, 119, 63), radius=14, fill=(0, 0, 0, 150), outline=(255, 255, 255, 200), width=2)
    desen.text((60, 32), "AI", font=ImageFont.truetype(font, 38), fill=(255, 255, 255, 255), anchor="mm")
    imagine.save(cale)
    return cale


def genereaza_placeholder(numar: int, descriere: str, font: str, cale: Path) -> Path:
    """Imagine de test 1080×1920: culoare + „Cadrul N” + începutul descrierii."""
    culoare = CULORI_PLACEHOLDER[(numar - 1) % len(CULORI_PLACEHOLDER)]
    imagine = Image.new("RGB", (LATIME, INALTIME), culoare)
    desen = ImageDraw.Draw(imagine)
    for x in range(0, LATIME, 120):  # grilă, ca mișcarea camerei să se vadă
        desen.line([(x, 0), (x, INALTIME)], fill=tuple(min(c + 25, 255) for c in culoare), width=2)
    for y in range(0, INALTIME, 120):
        desen.line([(0, y), (LATIME, y)], fill=tuple(min(c + 25, 255) for c in culoare), width=2)
    desen.text((LATIME / 2, 700), f"Cadrul {numar}", font=ImageFont.truetype(font, 120), fill="white", anchor="mm")
    detalii = "\n".join(textwrap.wrap(descriere, 34)[:4])
    desen.multiline_text((LATIME / 2, 900), detalii, font=ImageFont.truetype(font, 40), fill="white", anchor="ma", align="center")
    imagine.save(cale)
    return cale
