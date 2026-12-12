"""Prompturile de imagine pentru Magnific: personajul de referință și câte unul pe cadru."""

from app.models.idei import Cadru, IdeeSalvata, Stil

STIL_VIZUAL: dict[Stil, str] = {
    "cinematic": (
        "Cinematic film still, shot on 35mm, shallow depth of field, soft atmospheric light, "
        "subtle film grain, natural skin texture, vertical 9:16 composition."
    ),
    "ugc": (
        "Casual photo taken with a smartphone camera by a friend or as a selfie: natural angles (eye level, "
        "selfie arm's length, over-the-shoulder POV), ordinary everyday light (room lamps, daylight from a window, "
        "street light), not studio lighting, slight phone-camera look, real lived-in places, vertical 9:16."
    ),
}

REGULI = "Photorealistic. The person is fictional, not a celebrity or any real person. No text, captions or watermarks."


def prompt_personaj(salvata: IdeeSalvata) -> str:
    return (
        f"Character reference portrait, waist-up, facing the camera, neutral expression, "
        f"in the setting of the story. Character: {salvata.idee.personaj}\n"
        f"{STIL_VIZUAL[salvata.stil]} {REGULI} No logos."
    )


def prompt_cadru(salvata: IdeeSalvata, cadru: Cadru) -> str:
    parti = [
        f"Scene: {cadru.descriere}",
        f"The main character is the same person as in the reference image: {salvata.idee.personaj}",
        f"{STIL_VIZUAL[salvata.stil]} {REGULI}",
    ]
    brand = salvata.brand
    if brand and brand.nume.lower() in cadru.descriere.lower():
        parti.append(f"The product {brand.nume} ({brand.descriere}) appears naturally in the scene, not as an ad.")
    else:
        parti.append("No logos.")
    return "\n".join(parti)
