"""Grafica randată cu Pillow: textul de pe ecran, eticheta „AI” și imaginile placeholder."""

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.models.montaj import StilText

LATIME, INALTIME = 1080, 1920
LATIME_TEXT = 900  # zona sigură: TikTok acoperă marginile cu butoane
CARACTERE_PE_RAND = 22

CULORI_PLACEHOLDER = [(52, 73, 94), (142, 68, 73), (39, 103, 102), (110, 84, 148), (160, 110, 50), (60, 90, 140)]


def randeaza_text(text: str, stil: StilText, cale: Path) -> Path:
    """Textul pe mai multe rânduri, centrat, cu contur negru, pe fundal transparent."""
    font = ImageFont.truetype(stil.font, stil.marime)
    randuri = textwrap.wrap(text, CARACTERE_PE_RAND) or [""]
    inaltime_rand = int(stil.marime * 1.25)
    imagine = Image.new("RGBA", (LATIME_TEXT, inaltime_rand * len(randuri) + 2 * stil.contur), (0, 0, 0, 0))
    desen = ImageDraw.Draw(imagine)
    for i, rand in enumerate(randuri):
        desen.text(
            (LATIME_TEXT / 2, stil.contur + i * inaltime_rand),
            rand,
            font=font,
            fill=(*stil.culoare, 255),
            anchor="ma",
            stroke_width=stil.contur,
            stroke_fill=(0, 0, 0, 230),
        )
    imagine.save(cale)
    return cale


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
