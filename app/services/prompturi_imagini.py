"""Prompturile de imagine pentru Magnific: personajul de referință și câte unul pe plan.

Imaginile sunt pas intermediar spre video: fiecare plan e cadrul de start al unui plan de film,
deci arată ca un cadru dintr-un film, nu ca o fotografie pozată.
"""

from app.models.idei import IdeeSalvata, Plan

STIL_FILM = (
    "Cinematic film still from a feature film, vertical 9:16 frame. Shot on 35mm with an anamorphic lens, "
    "shallow depth of field, motivated practical lighting with strong contrast and atmosphere (haze, rim light), "
    "deliberate film composition, professionally color graded, subtle film grain, natural skin texture."
)

REGULI = (
    "Photorealistic. The person is fictional, not a celebrity or any real person. "
    "No text, captions or watermarks."
)

CANDID = (
    "The character never looks into the camera and is not posing: caught in the middle of the action, "
    "absorbed in the moment, as if the camera were not there."
)


def prompt_personaj(salvata: IdeeSalvata) -> str:
    """Referința de identitate: o singură persoană, clar vizibilă, privind în lateral (nu în cameră)."""
    return (
        f"Character reference, medium shot, three-quarter view, looking off-camera, in the setting of the story. "
        f"Character: {salvata.idee.personaj}\n{STIL_FILM} {REGULI} No logos."
    )


def prompt_plan(salvata: IdeeSalvata, plan: Plan) -> str:
    """Cadrul de start al planului: scena, momentul de început al acțiunii, același om ca în referință."""
    parti = [
        f"Scene: {plan.descriere}",
        f"Moment: the very beginning of this action: {plan.miscare}",
        f"The main character is the same person as in the reference image: {salvata.idee.personaj}. "
        "Use the reference only for identity (face, hair, body, clothes), never for its pose, framing or gaze.",
        CANDID,
        f"{STIL_FILM} {REGULI}",
    ]
    brand = salvata.brand
    if brand and brand.nume.lower() in plan.descriere.lower():
        parti.append(f"The product {brand.nume} ({brand.descriere}) appears naturally in the scene, not as an ad.")
    else:
        parti.append("No logos.")
    return "\n".join(parti)


SISTEM_VIDEO = """Ești director de imagine. Transformi descrierile de plan (în română) în prompturi pentru
un model image-to-video, în engleză. Imaginea de start există deja; promptul descrie doar ce se întâmplă
în cele ~5 secunde: mișcarea camerei (ex. slow dolly-in, handheld tracking, slow pan) și acțiunea personajului.
Reguli: o frază sau două, concrete; mișcare realistă și fizică naturală; personajul nu privește în cameră;
aspect cinematic de film; fără text pe ecran; fără schimbări de identitate sau decor."""


def cerere_prompturi_video(salvata: IdeeSalvata) -> str:
    linii = [f"Personaj: {salvata.idee.personaj}", "Planuri (în ordine):"]
    linii += [f"{i}. Imaginea de start: {p.descriere} | Mișcare: {p.miscare}" for i, p in enumerate(salvata.idee.planuri, 1)]
    linii.append("Întoarce câte un prompt pe plan, în aceeași ordine, în `prompturi`.")
    return "\n".join(linii)
