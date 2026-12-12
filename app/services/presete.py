"""Presetele de montaj, câte unul pe stil."""

from app.models.idei import Stil
from app.models.montaj import Preset, StilText

FONT_TITLU = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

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

PRESETE: dict[Stil, Preset] = {
    "cinematic": Preset(
        nume="cinematic",
        tranzitie="fade",
        durata_tranzitie=0.5,
        miscari=["zoom_in", "pan_dreapta", "zoom_out", "pan_stanga", "pan_sus"],
        intensitate_miscare=0.10,
        grading=GRADING_CINEMATIC,
        fade_video=0.6,
        fade_audio_final=1.2,
        text=StilText(
            font=FONT_TITLU,
            marime=64,
            culoare=(255, 255, 255),
            contur=4,
            pozitie_y=0.66,
            durata_fade=0.5,
            ridicare_px=24,
        ),
    ),
}


def preset_pentru(stil: Stil) -> Preset:
    """Presetul stilului; până facem `ugc`, cade pe `cinematic`."""
    return PRESETE.get(stil, PRESETE["cinematic"])
