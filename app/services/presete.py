"""Presetele de montaj, câte unul pe stil."""

from app.models.idei import Stil
from app.models.montaj import Preset, StilText

FONT_TITLU = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_ELEGANT = "/System/Library/Fonts/Avenir Next.ttc"  # index 2 = Demi Bold

# Grading de film: contrast puțin mai mare, culori ușor stinse, umbre reci și lumini calde,
# vignetă și grăunte fin.
GRADING_CINEMATIC = ",".join(
    [
        "eq=contrast=1.08:saturation=0.82:brightness=-0.015",
        "colorbalance=rs=-0.05:gs=0.0:bs=0.06:rh=0.06:gh=0.02:bh=-0.05",
        "vignette=angle=PI/5",
        "noise=alls=5:allf=t",
    ]
)

# UGC: imagine naturală de telefon, fără look de film.
GRADING_UGC = "eq=contrast=1.03:saturation=1.06"

PRESETE: dict[Stil, Preset] = {
    "cinematic": Preset(
        nume="cinematic",
        tranzitie="fade",
        durata_tranzitie=0.5,
        miscari=["zoom_in", "pan_dreapta", "zoom_out", "pan_stanga", "pan_sus"],
        intensitate_miscare=0.14,  # 14% zoom / panoramare pe cadru, vizibil dar lin
        miscare_lina=True,
        grading=GRADING_CINEMATIC,
        fade_video=0.6,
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
    "ugc": Preset(
        nume="ugc",
        tranzitie="none",  # tăieturi seci, pe beat
        durata_tranzitie=0.0,
        miscari=["zoom_in", "mana", "pan_dreapta", "zoom_out", "mana", "pan_stanga"],
        intensitate_miscare=0.12,  # pe cadre de 1–3 s: mișcare scurtă și energică
        grading=GRADING_UGC,
        fade_video=0.15,
        fade_audio_final=0.8,
        text=StilText(
            font=FONT_TITLU,
            marime=70,
            culoare=(0, 0, 0),
            contur=0,
            pozitie_y=0.30,
            durata_fade=0.06,
            ridicare_px=0,
            animatie="pop",
            fundal=(255, 255, 255, 245),
        ),
    ),
}


def preset_pentru(stil: Stil) -> Preset:
    return PRESETE[stil]
