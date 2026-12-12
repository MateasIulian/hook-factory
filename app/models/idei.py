"""Modelele pentru /idei: cererea, fragmentul, ideile și ce întoarce Claude."""

from typing import Literal

from pydantic import BaseModel, Field

from app.models.baza import SchemaStricta
from app.models.piesa import Vers

Durata = Literal[20, 40, 60]
Format = Literal["mini_film", "teaser_film", "pov", "dans_tranzitie", "contrast_amuzant", "ugc"]  # ugc: adăugire după v5


class Brand(BaseModel):
    nume: str = Field(min_length=1)
    descriere: str = ""
    poza_url: str | None = None  # rezervat, încă nefolosit


class IdeiCerere(BaseModel):
    piesa_id: str
    durata: Durata
    format: Format
    brand: Brand | None = None


class Fragment(BaseModel):
    start: float
    final: float
    motiv: str
    moment_cheie: float | None = None  # secunde de la începutul clipului: versul-cheie sau saltul de energie
    versuri: list[Vers] = []  # adăugire opțională după v5: versurile din fragment, timpi relativi la clip


class CandidatFragment(BaseModel):
    start: float
    final: float
    energie_medie: float
    moment_cheie: float  # relativ la `start`


class Plan(SchemaStricta):
    """Un plan video de ~5 s: o imagine în storyboard, apoi un singur video."""

    descriere: str  # imaginea de start a planului (storyboard)
    miscare: str  # mișcarea camerei și acțiunea personajului (promptul video)


class Cadru(SchemaStricta):
    """O tăietură din montaj, pe beat: un moment dintr-un plan."""

    de_la: float
    pana_la: float
    plan: int  # numărul planului din `planuri`, de la 1
    vers: str = ""  # adăugire opțională după v5: versul care se aude în tăietură ("" = instrumental)


class TextEcran(SchemaStricta):
    de_la: float
    pana_la: float
    text: str


class IdeeClaude(SchemaStricta):
    """O idee așa cum o scrie Claude (fără ID)."""

    titlu: str
    rezumat: str
    personaj: str
    planuri: list[Plan]
    cadre: list[Cadru]
    text_ecran: list[TextEcran]


class AnalizaPiesei(SchemaStricta):
    """Ce a înțeles regizorul din piesă înainte de poveste."""

    atmosfera: str  # ex. veselă de vară, tristă și intimă, de petrecere
    energie: str  # ex. mare, dansantă / mică, lentă
    tema: str  # tema versurilor, într-o frază
    ton_poveste: str  # tonul potrivit pentru poveste (și ce ton NU se potrivește)


class NotaIdee(SchemaStricta):
    """Autoevaluarea unei idei, note de la 1 la 5."""

    titlu: str
    ton: int  # tonul se potrivește cu piesa?
    hook: int  # hook vizual în primele 3 s?
    versuri: int  # legătura cu versurile, măcar un cadru arată ce se cântă?
    rasturnare: int  # are o răsturnare?
    share: int  # „aș da share?”
    rescrisa: bool  # a fost rescrisă după prima notare
    potrivire_piesa: int = 0  # ugc: atmosfera se potrivește cu piesa? (≤ 2 dacă ar merge la fel pe o piesă tristă sau pe rap)


class RaspunsClaude(SchemaStricta):
    """Schema răspunsului structurat cerut de la Claude."""

    analiza_piesei: AnalizaPiesei
    candidat_ales: int
    motiv_fragment: str
    vers_cheie: str  # versul-cheie al refrenului din fragmentul ales, exact ca în listă ("" dacă e instrumental)
    idei: list[IdeeClaude]
    autoevaluare: list[NotaIdee]  # câte una pe idee, pentru versiunea finală


class Idee(IdeeClaude):
    idee_id: str


class IdeiRaspuns(BaseModel):
    piesa_id: str
    durata: int  # la API: 20 | 40 | 60 (validat la cerere); intern se pot face și alte durate
    format: Format
    fragment: Fragment
    idei: list[Idee]


class Sunet(BaseModel):
    """Un sunet de ambianță (SFX Magnific), pus sub muzică la montaj."""

    prompt: str  # ce se aude, în engleză
    durata: int  # secunde generate (audio_sfx_generate: 1–30)
    de_la: float  # unde intră în clip
    pana_la: float  # unde se termină (după fade-out)
    volum: float = 0.18  # liniar, față de muzică (≈ −15 dB)
    fade_in: float = 0.3
    fade_out: float = 0.8


class Regie(BaseModel):
    """Opțiuni interne de regie pentru un clip anume (ex. clipul „erou”), peste regulile automate."""

    variante_imagine: int = 1  # câte imagini pe plan la storyboard; controlul de calitate o alege pe cea mai bună
    modele_video: dict[int, str] = {}  # planul → modelul video (cheie din film.MODELE_VIDEO), peste alegerea automată
    max_taietura: float = 5.0  # secunde; clipul erou acceptă 12 beat-uri (~5,1 s), ca să nu rămână negru la final
    personaj_ghid: bool = False
    # Film legat: cadrele se înlănțuie (startul cadrului N+1 = ultimul frame al cadrului N), fiecare cu un cadru
    # de final dat de o imagine-cheie. `chei` = scenele (engleză) K0..Kn: K0 = startul cadrului 1, Ki = finalul cadrului i.
    inlantuit: bool = False
    chei: list[str] = []
    sunete: list[Sunet] = []  # ambianța sub muzică (ploaie, tren, uși)
    control_extra: dict[int, str] = {}
    zoom: float = 1.0  # zoom digital fix la montaj, cu crop-ul lipit sus (> 1 = mai aproape)
    pozitii_text: dict[int, float] = {}  # textul j → centrul pe verticală (fracție), ales să nu acopere fețele  # verificări în plus la controlul unui cadru (ex. felinarele nu se transformă)  # personajul după ghidul Magnific „Character Pipeline”: fotografie cu blitz + character sheet


class IdeeSalvata(BaseModel):
    """Tot ce are nevoie /genereaza ca să facă clipul dintr-un singur idee_id."""

    idee: Idee
    piesa_id: str
    durata: int
    format: Format
    fragment: Fragment
    brand: Brand | None = None
    analiza_piesei: AnalizaPiesei | None = None  # intern: cum a citit regizorul piesa
    autoevaluare: NotaIdee | None = None  # intern: notele ideii
    regie: Regie = Regie()  # intern: variante de imagine, modelul video pe plan
