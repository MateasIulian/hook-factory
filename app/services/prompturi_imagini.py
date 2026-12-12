"""Prompturile de imagine pentru Magnific: personajul de referință și câte unul pe plan.

Imaginile sunt pas intermediar spre video: fiecare plan e cadrul de start al unui plan de film,
deci arată ca un cadru dintr-un film, nu ca o fotografie pozată.
"""

from app.models.baza import SchemaStricta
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
- La planurile marcate [REFERINȚE] (ghidul Magnific „Making it move”): spune ce e fiecare imagine
  ("Image 1 is the start frame; image 2 is her identity photo; image 3 is her character sheet: same face and outfit")
  și descrie ce se întâmplă secundă cu secundă ("0-2s: ..., 2-4s: ...").
O frază sau două, concrete, în engleză."""


def plan_moment_cheie(salvata: IdeeSalvata) -> int | None:
    """Planul tăieturii în care cade momentul-cheie al fragmentului (singurul cu slow-motion)."""
    return plan_la_moment(salvata.idee.cadre, salvata.fragment.moment_cheie)


def cerere_prompturi_video(salvata: IdeeSalvata, cu_referinte: frozenset[int] = frozenset()) -> str:
    """`cu_referinte`: planurile care primesc și fotografia și foaia personajului ca referințe."""
    cheie = plan_moment_cheie(salvata)
    linii = [f"Personaj: {salvata.idee.personaj}", "Planuri (în ordine):"]
    for i, p in enumerate(salvata.idee.planuri, 1):
        if salvata.format == "ugc":  # ugc: niciodată slow motion, nici pe poantă
            marcaj = " [POANTA, timp real]" if i == cheie else " [timp real]"
        else:
            marcaj = " [MOMENT-CHEIE: slow-motion permis]" if i == cheie else " [timp real, fără slow-motion]"
        marcaj += " [REFERINȚE]" if i in cu_referinte else ""
        linii.append(f"{i}.{marcaj} Imaginea de start: {p.descriere} | Mișcare: {p.miscare}")
    linii.append("Întoarce câte un prompt pe plan, în aceeași ordine, în `prompturi`.")
    return "\n".join(linii)


# Ghidul Magnific „Character Pipeline”, persoană obișnuită (Track D): o fotografie full-body cu blitz direct,
# pe un perete gri-cărbune, cu modelul care dă cele mai reale fețe; apoi o foaie de personaj din ea.
MODEL_PERSONAJ_GHID = "imagen-nano-banana-2-1"
FORMAT_PERSONAJ_GHID = "2:3"


class PrompturiImagine(SchemaStricta):
    personaj: str  # descrierea persoanei pentru fotografia de referință (engleză)
    planuri: list[str]  # scena fiecărui plan, cadrul de start (engleză)


SISTEM_IMAGINI = """You are the director of photography of a realistic music video. You turn the Romanian character and shot
descriptions into English image prompts. Style words (camera, film stock, grading) are added separately: do not write them.

`personaj`: the character for a full-body reference photo, as one phrase that continues "full body portrait of ...":
age, ethnicity, three or four facial features, hair; then "wearing" and the outfit, each garment with its material,
colour and wear; then a natural pose with presence (weight on one leg, arms relaxed at the sides, looking slightly off
camera). Only the person: no setting, no weather, no props in the hands. An invented adult, not a real person.

`planuri`: one English paragraph per shot, in order, describing the start frame of the shot: shot size and angle,
where the character is and what she does at the very beginning of the action, her full outfit repeated explicitly
(and the state of any accessory), other people only exactly as described (for example only as reflections in windows),
the real light sources, the weather and the setting. Hands are never close to the camera and never handle small
objects. The character never looks into the camera."""


def cerere_prompturi_imagine(salvata: IdeeSalvata) -> str:
    idee = salvata.idee
    linii = [f"Personaj: {idee.personaj}", "Planuri (în ordine):"]
    linii += [f"{i}. Imaginea de start: {p.descriere} | Acțiunea care urmează: {p.miscare}" for i, p in enumerate(idee.planuri, 1)]
    linii.append("Întoarce `personaj` și câte un prompt pe plan, în aceeași ordine, în `planuri`.")
    return "\n".join(linii)


def prompt_personaj_foto(descriere: str) -> str:
    """Fotografia de referință a personajului (Track D din ghid)."""
    return (
        f"phone flash photo, full body portrait of {descriere}, natural face and body proportions, "
        "standing close against a dark charcoal grey wall, direct on-camera flash, hard shadow on the wall, "
        f"real skin texture, pores, real fabric texture, slight noise. {REGULI}"
    )


def prompt_plan_ghid(scena: str) -> str:
    """Cadrul de start al unui plan, cu fotografia personajului (imaginea 1) și foaia lui (imaginea 2) ca referințe."""
    return "\n".join([
        f"Scene: {scena}",
        "Image 1 is the main character's identity: the same face, hair, body and clothes. Image 2 is her character "
        "sheet: the same outfit from the front and back, and the same face. Use them only for identity and wardrobe, "
        "never for their pose, framing, flash lighting or grey wall. Every object exists only once.",
        CANDID,
        f"{STIL_FILM} {REGULI} No logos.",
    ])


# UGC: totul trebuie să pară filmat cu telefonul de un tânăr real; nimic de film, de studio sau de reclamă.
STIL_TELEFON = (
    "Vertical 9:16 frame from an iPhone video, handheld, as if a young person or their friend just filmed it: phone camera "
    "look, a little noise in the dark areas, slight motion blur, phone HDR, automatic exposure, natural unsaturated colors, "
    "deep focus with no cinematic bokeh. Light only from real sources in the place (room lamp, kitchen bulb, street lights, "
    "car headlights, phone screen); mixed warm and cool light is fine. Real skin with pores, small imperfections and redness, "
    "no retouching, no plastic or glossy skin, a natural slightly asymmetric face, natural slightly messy hair. An ordinary, "
    "slightly messy real place with everyday objects around. Not an ad, not a film still, not a studio photo, nobody posing."
)

SISTEM_IMAGINI_UGC = """You turn Romanian character and shot descriptions for a TikTok UGC clip into English image prompts.
The clip must look filmed on a phone by a real young person, not an ad and not a film. Style words are added separately.

`personaj`: the person for a full-body reference photo, as one phrase that continues "full body portrait of ...": age
(18-25), ethnicity, three or four ordinary facial features (not model-like), natural slightly messy hair; then "wearing"
and everyday clothes, each with material, colour and wear; then a relaxed natural pose. No setting, no props in the hands.

`planuri`: one English paragraph per shot, in order, describing the start frame: how the phone is held (selfie with the
front camera at arm's length, or filmed by a friend with the main camera), the phone-video framing, where the person is
and the very beginning of the action, a natural expression (they may look straight into the lens like on TikTok), the
everyday outfit repeated explicitly, the ordinary place with real mess and everyday objects (glasses, clothes thrown
around, chargers), and the real light sources. Hands never close to the lens handling small objects. Nobody poses.
Romanian food and objects are described visually, not only by name (image models do not know them): for example
sarmale are small rolls of pickled cabbage leaves, yellow-green, in tomato sauce; mici are skinless grilled minced-meat
sausages; cozonac is a braided sweet bread with walnut swirls; covrigi are pretzel rings with salt and sesame."""

SISTEM_VIDEO_UGC = """Ești operator UGC: transformi descrierile de plan (în română) în prompturi pentru un model image-to-video,
în engleză, pentru un clip care trebuie să pară filmat cu telefonul de un tânăr real. Imaginea de start există deja.
Reguli:
- Filmat din mână cu un iPhone (selfie cu camera frontală sau filmat de un prieten), cu tremur natural ușor și ajustări
  automate de expunere și focus. Fără mișcări de cameră line sau cinematice, fără dronă, fără gimbal.
- Timp real, viteză naturală. NICIODATĂ slow motion.
- O singură acțiune simplă și naturală (râde, își dă ochii peste cap, se uită în cameră, ridică mâinile).
- Fără lip-sync: personajul nu cântă și nu vorbește.
- Fizică naturală, fețe și mâini stabile, aceeași identitate, aceleași haine și același loc ca în imaginea de start.
- Fără text pe ecran. Fără efecte.
- Mâncarea și obiectele specific românești se descriu VIZUAL, nu doar cu numele (modelele video nu le cunosc): de exemplu, sarmalele sunt rulouri mici în foi de varză murată, galben-verzui, în sos de roșii; mititeii sunt cârnăciori fără membrană, rumeniți pe grătar; cozonacul e o pâine dulce împletită, cu vârtejuri de nucă; covrigii sunt inele de aluat cu sare și susan.
  În prompt scrii descrierea vizuală, în engleză (ex. "small rolls of pickled cabbage leaves in tomato sauce").
O frază sau două, concrete, în engleză."""


def prompt_plan_ghid_ugc(scena: str) -> str:
    """Cadrul de start al unui plan UGC: fotografia (imaginea 1) și foaia personajului (imaginea 2) dau identitatea;
    persoana poate privi în cameră, ca pe TikTok."""
    return "\n".join([
        f"Scene: {scena}",
        "Image 1 is the person's identity: the same face, hair, body and clothes. Image 2 is their character sheet: the same "
        "outfit and the same face. Use them only for identity and wardrobe, never for their pose, framing, flash lighting "
        "or grey wall. Every object exists only once.",
        f"{STIL_TELEFON} {REGULI} No logos.",
    ])
