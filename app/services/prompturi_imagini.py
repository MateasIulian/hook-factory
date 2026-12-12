"""Prompturile de imagine pentru Magnific: personajul de referință și câte unul pe plan.

Imaginile sunt pas intermediar spre video: fiecare plan e cadrul de start al unui plan de film,
deci arată ca un cadru dintr-un film, nu ca o fotografie pozată.
"""

from app.models.idei import IdeeSalvata, Plan
from app.services.taieturi import plan_la_moment

STIL_FILM = (
    "Photorealistic frame from a feature film shot on an ARRI Alexa 35, vertical 9:16. Fine natural film grain, "
    "real skin texture with pores and imperfections, no retouching or plastic smoothness. Light only from real sources "
    "visible in the frame (street lamps, neon signs, sun, windows), with natural falloff and shadows. Natural, "
    "asymmetric composition, as if the camera operator caught the moment. Believable clothes and places "
    "of a real European city. Subtle, true-to-life color grading, no CGI, no illustration, no oversaturation."
)

REGULI = (
    "The person is fictional, not a celebrity or any real person. "
    "No text, captions or watermarks."
)

CANDID = (
    "The characters never pose and never look into the camera: they are caught in the middle of an action, "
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
        "Use the reference only for identity (face, hair, body, clothes), never for its pose, framing or gaze. "
        "Accessories and props are exactly as stated in the Scene (who wears the sunglasses, the hat, the bandana); "
        "the Scene overrides the character description for them, and every object exists only once.",
        CANDID,
        f"{STIL_FILM} {REGULI}",
    ]
    brand = salvata.brand
    if brand and brand.nume.lower() in plan.descriere.lower():
        parti.append(f"The product {brand.nume} ({brand.descriere}) appears naturally in the scene, not as an ad.")
    else:
        parti.append("No logos.")
    return "\n".join(parti)


SISTEM_VIDEO = """Ești director de imagine pentru un film realist. Transformi descrierile de plan (în română) în prompturi
pentru un model image-to-video, în engleză. Imaginea de start există deja; promptul descrie doar ce se întâmplă
în secundele planului.
Reguli de realism:
- O singură acțiune simplă și naturală (walking, turning the head, laughing, taking someone's hand), fără coregrafii.
- Mișcare în TIMP REAL, viteză naturală. Slow-motion DOAR la planul marcat MOMENT-CHEIE.
- Cameră ținută în mână sau pe gimbal, cu mișcări mici și naturale (slight handheld drift, gentle push-in);
  fără dronă, macara, zoom rapid sau mișcări spectaculoase.
- Fizică naturală, fețe și mâini stabile, aceeași identitate și același decor ca în imaginea de start.
- Personajul nu privește în cameră (dacă planul nu cere explicit altfel). Fără text pe ecran.
- Continuitate: accesoriile rămân exact ca în imaginea de start și în descriere; spune explicit cine poartă
  ochelarii, pălăria, bandana (ex. "he is NOT wearing sunglasses; the sunglasses are on her face").
  Obiectele nu apar, nu dispar și nu se dublează.
- Mâini: departe de cameră, fără manipularea fină a obiectelor mici; acțiunea vine din corp, cap și față.
O frază sau două, concrete, în engleză."""


def plan_moment_cheie(salvata: IdeeSalvata) -> int | None:
    """Planul tăieturii în care cade momentul-cheie al fragmentului (singurul cu slow-motion)."""
    return plan_la_moment(salvata.idee.cadre, salvata.fragment.moment_cheie)


def cerere_prompturi_video(salvata: IdeeSalvata) -> str:
    cheie = plan_moment_cheie(salvata)
    linii = [f"Personaj: {salvata.idee.personaj}", "Planuri (în ordine):"]
    for i, p in enumerate(salvata.idee.planuri, 1):
        marcaj = " [MOMENT-CHEIE: slow-motion permis]" if i == cheie else " [timp real, fără slow-motion]"
        linii.append(f"{i}.{marcaj} Imaginea de start: {p.descriere} | Mișcare: {p.miscare}")
    linii.append("Întoarce câte un prompt pe plan, în aceeași ordine, în `prompturi`.")
    return "\n".join(linii)
