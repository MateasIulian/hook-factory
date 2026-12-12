"""Prompturile de imagine pentru Magnific: personajul de referință și câte unul pe cadru."""

from app.models.idei import IdeeSalvata, Plan

STIL_VIZUAL = (
    "Cinematic film still, shot on 35mm, shallow depth of field, soft atmospheric light, "
    "subtle film grain, natural skin texture, vertical 9:16 composition."
)

REGULI = "Photorealistic. The person is fictional, not a celebrity or any real person. No text, captions or watermarks."


def prompt_personaj(salvata: IdeeSalvata) -> str:
    return (
        f"Character reference portrait, waist-up, facing the camera, neutral expression, "
        f"in the setting of the story. Character: {salvata.idee.personaj}\n"
        f"{STIL_VIZUAL} {REGULI} No logos."
    )


def prompt_plan(salvata: IdeeSalvata, plan: Plan) -> str:
    parti = [
        f"Scene: {plan.descriere}",
        f"The main character is the same person as in the reference image: {salvata.idee.personaj}",
        f"{STIL_VIZUAL} {REGULI}",
    ]
    brand = salvata.brand
    if brand and brand.nume.lower() in plan.descriere.lower():
        parti.append(f"The product {brand.nume} ({brand.descriere}) appears naturally in the scene, not as an ad.")
    else:
        parti.append("No logos.")
    return "\n".join(parti)
