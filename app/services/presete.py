"""Presetele de montaj. Acum unul singur, cinematic, pentru toate formatele."""

from app.models.idei import Format
from app.models.montaj import Preset, StilText

FONT_TITLU = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"  # eticheta AI, placeholdere
FONT_ELEGANT = "/System/Library/Fonts/Avenir Next.ttc"  # index 2 = Demi Bold

# Look de film, scris de la zero (12.12): grading cald și contrastat, cu negrul ușor ridicat și luminile
# rotunjite (curba S), vignetă discretă și grain fin. Halation-ul (strălucirea caldă din jurul luminilor
# puternice) se adaugă separat, în montaj, pentru că are nevoie de un graf cu două ramuri.
GRADING_CINEMATIC = ",".join(
    [
        "curves=master='0/0.025 0.25/0.21 0.5/0.5 0.75/0.79 1/0.965'",
        "eq=contrast=1.06:saturation=0.94",
        "colorbalance=rs=0.02:bs=-0.03:rm=0.035:bm=-0.03:rh=0.05:gh=0.015:bh=-0.05",
        "vignette=angle=PI/6.5",
    ]
)

PRESETE: dict[str, Preset] = {
    "cinematic": Preset(
        nume="cinematic",
        tranzitie="none",  # tăieturi seci pe beat, fără crossfade sau dublă expunere
        durata_tranzitie=0.0,
        miscari=["zoom_in", "pan_dreapta", "zoom_out", "pan_stanga", "pan_sus"],
        intensitate_miscare=0.14,  # 14% zoom / panoramare pe cadru, vizibil dar lin
        miscare_lina=True,
        grading=GRADING_CINEMATIC,
        halation=0.28,
        grain=5,
        fade_final=1.0,
        fade_audio_final=1.2,
        text=StilText(
            font=FONT_ELEGANT,
            index_font=2,
            marime=62,
            culoare=(255, 255, 255),
            contur=0,
            umbra=True,
            pozitie_y=0.66,
            durata_fade=0.8,  # apariție și dispariție lente
            ridicare_px=16,
        ),
    ),
}


# UGC: imaginea rămâne ca de telefon (fără grading, grain, halation, vignetă, fără fade), tăieturi seci,
# text TikTok alb cu contur negru, în zona sigură de sus, maximum 2 rânduri.
PRESETE["ugc"] = Preset(
    nume="ugc",
    tranzitie="none",
    durata_tranzitie=0.0,
    miscari=["mana"],  # previzualizarea din imagini: telefon ținut în mână
    intensitate_miscare=0.06,
    grading="",
    fade_final=0.0,
    fade_audio_final=0.4,
    text=StilText(
        font=FONT_TITLU,
        marime=64,
        culoare=(255, 255, 255),
        contur=6,
        pozitie_y=0.24,  # sub taburile TikTok, deasupra fețelor
        durata_fade=0.05,  # apare dintr-odată, ca un text pus în aplicație
        ridicare_px=0,
        max_randuri=2,
    ),
)


def preset_pentru(format: Format) -> Preset:
    """Formatele de poveste au aspect cinematic de film; ugc arată ca filmat cu telefonul."""
    return PRESETE["ugc"] if format == "ugc" else PRESETE["cinematic"]
