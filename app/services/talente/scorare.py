"""Scorarea deterministă a talentelor pentru un brand: funcții pure, fără Claude și fără efecte secundare.

Fiecare componentă întoarce un `float` între 0 și 1 sau `None` când lipsesc datele de bază.
`None` intră în scor cu VALOARE_NEUTRA (nu cu 0) și apare în `componente_neutre`.
"""

from dataclasses import dataclass

from app.models.talente import (
    BrandInput,
    Exclus,
    PlajaPret,
    ProfilBrand,
    Risc,
    ScorDetaliat,
    Talent,
)
from app.services.talente import config as c
from app.services.talente.catalog import sursa_platformei_principale
from app.services.talente.text import contine, normalizeaza

Interval = tuple[int, int]
MESAJ_CONFLICT = "Posibil conflict de categorie, de verificat cu agenția."


@dataclass(frozen=True)
class Criterii:
    """Tot ce contează pentru scor: profilul brandului (AI) și datele date de brand."""

    valori: tuple[str, ...]
    ton: tuple[str, ...]
    interese: tuple[str, ...]
    categorii: tuple[str, ...]
    categorie_produs: str
    teme_evitate: tuple[str, ...]
    buget: float | None
    varsta: Interval | None
    platforme: tuple[str, ...] | None
    teme_domeniu: tuple[str, ...] = ()  # v5.9, din profil; gol = profil vechi sau de rezervă

    @classmethod
    def din_brand(cls, brand: BrandInput, profil: ProfilBrand) -> "Criterii":
        public = brand.public_tinta
        return cls(
            valori=tuple(profil.valori),
            ton=tuple(profil.ton),
            interese=tuple(profil.interese_public),
            categorii=tuple(profil.categorii_relevante),
            categorie_produs=profil.categorie_produs,
            teme_evitate=tuple(profil.teme_evitate),
            buget=brand.buget_eur,
            varsta=(public.varsta_min, public.varsta_max) if public else None,
            platforme=tuple(brand.platforme_dorite) if brand.platforme_dorite else None,
            teme_domeniu=tuple(profil.teme_domeniu),
        )


@dataclass(frozen=True)
class Evaluare:
    """Rezultatul scorării unui talent (neexclus)."""

    talent: Talent
    scor: float  # 0–100, nerotunjit (pentru ordonare): scorul final, după plafonul de nișă
    componente: dict[str, float | None]
    modificator: float
    valori_comune: list[str]
    categorii_comune: list[str]
    riscuri: list[Risc]
    plaja: PlajaPret
    in_buget: bool | None
    scor_brut: float  # înainte de plafonul de nișă
    teme_brand: tuple[str, ...]  # categoriile brandului fără cele generice
    teme_comune: list[str]
    teme_domeniu: tuple[str, ...]  # temele care descriu domeniul produsului; gol = pragul nu se aplică
    domeniu_comune: list[str]

    @property
    def sub_prag_nisa(self) -> bool:
        return sub_prag_nisa(self.teme_domeniu, self.domeniu_comune)

    @property
    def componente_neutre(self) -> list[str]:
        return [nume for nume, valoare in self.componente.items() if valoare is None]

    @property
    def scor_detaliat(self) -> ScorDetaliat:
        valori = {nume: round(neutru(v), 2) for nume, v in self.componente.items()}
        return ScorDetaliat(**valori, modificator_atentie=self.modificator)


def neutru(valoare: float | None) -> float:
    return c.VALOARE_NEUTRA if valoare is None else valoare


# --- Date despre talent ---


def interval_varsta(text: str | None) -> Interval | None:
    """„18-24” → (18, 24); textul lipsă sau ilizibil = necunoscut."""
    if not text:
        return None
    parti = text.replace("–", "-").split("-")
    try:
        minim, maxim = (int(p.strip()) for p in parti)
    except ValueError:
        return None
    return (minim, maxim) if minim <= maxim else None


def suprapunere_intervale(a: Interval, b: Interval) -> float:
    """Raportul de suprapunere (ani comuni / ani acoperiți de cel puțin unul), intervale închise."""
    comuni = max(0, min(a[1], b[1]) - max(a[0], b[0]) + 1)
    total = (a[1] - a[0] + 1) + (b[1] - b[0] + 1) - comuni
    return comuni / total


def public_cu_minori(talent: Talent) -> bool | None:
    """True: mențiunea despre minori sau public estimat sub 18 ani; None: vârsta publicului e necunoscută."""
    if any(contine(a, c.CUVANT_MINORI) for a in talent.atentie_brand):
        return True
    varsta = interval_varsta(talent.public_estimat.varsta)
    if varsta is None:
        return None
    return varsta[0] < c.VARSTA_MAJORAT


def comune(cautate: tuple[str, ...], existente: list[str]) -> list[str]:
    """Elementele din `cautate` care apar și în `existente` (fără diacritice și majuscule), în ordine."""
    normalizate = {normalizeaza(e) for e in existente}
    return [x for x in cautate if normalizeaza(x) in normalizate]


# --- Componentele ---


def scor_valori(valori_brand: tuple[str, ...], ton_brand: tuple[str, ...], talent: Talent) -> float | None:
    """80% valorile comune (ponderate după ordinea brandului) + 20% tonul comun."""
    if not valori_brand:
        return None
    ponderi = dict(zip(valori_brand, c.PONDERI_ORDINE_VALORI, strict=False))
    valori_talent = {v.valoare for v in talent.valori}
    suprapunere = sum(p for v, p in ponderi.items() if v in valori_talent) / sum(ponderi.values())
    ton = c.VALOARE_NEUTRA if not ton_brand else float(bool(set(ton_brand) & set(talent.ton)))
    return c.POND_VALORI_SUPRAPUNERE * suprapunere + c.POND_VALORI_TON * ton


def scor_public(varsta_brand: Interval | None, interese_brand: tuple[str, ...], talent: Talent) -> float | None:
    """60% suprapunerea intervalelor de vârstă + 40% interesele comune."""
    varsta_talent = interval_varsta(talent.public_estimat.varsta)
    if varsta_brand is None or varsta_talent is None:
        return None
    varsta = suprapunere_intervale(varsta_brand, varsta_talent)
    if interese_brand:
        interese = len(comune(interese_brand, talent.public_estimat.interese)) / len(interese_brand)
    else:
        interese = c.VALOARE_NEUTRA
    return c.POND_PUBLIC_VARSTA * varsta + c.POND_PUBLIC_INTERESE * interese


def scor_nisa(categorii_brand: tuple[str, ...], talent: Talent) -> float | None:
    """Ce parte din categoriile relevante ale brandului se regăsesc în categoriile și conținutul talentului."""
    if not categorii_brand:
        return None
    return len(comune(categorii_brand, [*talent.categorii_gtu, *talent.tip_continut])) / len(categorii_brand)


def teme(categorii: tuple[str, ...]) -> tuple[str, ...]:
    """Categoriile tematice ale brandului: fără cele generice de format sau platformă (TikTok, clipuri_scurte…)."""
    generice = {normalizeaza(g) for g in c.CATEGORII_GENERICE}
    return tuple(x for x in categorii if normalizeaza(x) not in generice)


def teme_domeniu(criterii: Criterii) -> tuple[str, ...]:
    """Temele de domeniu ale brandului: cele alese explicit în profil, fără generice; dacă lipsesc (profil vechi
    sau de rezervă), primele NR_TEME_DOMENIU_REZERVA teme din categoriile relevante."""
    return teme(criterii.teme_domeniu) or teme(criterii.categorii)[: c.NR_TEME_DOMENIU_REZERVA]


def sub_prag_nisa(domeniu: tuple[str, ...], domeniu_comune: list[str]) -> bool:
    """Sub prag: brandul are teme de domeniu, iar talentul nu are niciuna dintre ele."""
    return bool(domeniu) and not domeniu_comune


def scor_final(scor: float, sub_prag: bool) -> float:
    """Pragul de nișă: fără temă de domeniu comună, scorul e plafonat, ca bugetul și valorile să nu ajungă singure sus."""
    return min(scor, c.PLAFON_NISA) if sub_prag else scor


def scor_buget(buget: float | None, nivel: str) -> float | None:
    """1 de la minimul plajei în sus; sub minim scade liniar până la 0 la jumătate din minim.

    La mega (fără plajă, „Premium, la cerere”): 0,5 de la PRAG_BUGET_MEGA în sus, altfel 0,1."""
    if buget is None:
        return None
    plaja = c.PLAJE_PRET[nivel]
    if plaja is None:
        return c.BUGET_MEGA if buget >= c.PRAG_BUGET_MEGA else c.BUGET_MEGA_SUB_PRAG
    minim = plaja[0]
    jumatate = minim / 2
    if buget >= minim:
        return 1.0
    if buget <= jumatate:
        return 0.0
    return (buget - jumatate) / jumatate


def scor_platforme(platforme: tuple[str, ...] | None, talent: Talent) -> float | None:
    """Fracțiunea platformelor dorite pe care talentul are cel puțin PRAG_URMARITORI (lipsă = zero)."""
    if not platforme:
        return None
    dorite = list(dict.fromkeys(platforme))
    acoperite = [p for p in dorite if (u := talent.urmaritori.get(p)) and u.valoare >= c.PRAG_URMARITORI]
    return len(acoperite) / len(dorite)


def modificator_atentie(rata: float | None) -> float:
    """Puncte în plus sau în minus din rata de vizualizare TikTok; necunoscută = 0 (neutru)."""
    if rata is None:
        return 0.0
    if rata >= c.RATA_MARE:
        puncte = c.BONUS_RATA_MARE
    elif rata <= c.RATA_MICA:
        puncte = c.PENALIZARE_RATA_MICA
    else:
        puncte = 0.0
    return max(-c.MODIFICATOR_MAXIM, min(c.MODIFICATOR_MAXIM, puncte))


def scor_total(componente: dict[str, float | None], modificator: float) -> float:
    baza = sum(c.PONDERI[nume] * neutru(valoare) for nume, valoare in componente.items()) * 100
    return max(0.0, min(100.0, baza + modificator))


# --- Filtre, riscuri, preț ---


def subiect_atentionare(text: str) -> str:
    """Atenționările au forma „subiect: sfat pentru brand”; contează doar subiectul.

    Ex. „Publicul estimat poate include și minori: evitați … (alcool, pariuri)” e despre minori, nu despre alcool."""
    return text.split(":", 1)[0]


def tema_evitata(teme: tuple[str, ...], talent: Talent) -> str | None:
    texte = [*talent.tip_continut, *map(subiect_atentionare, talent.atentie_brand)]
    return next((tema for tema in teme if any(contine(text, tema) for text in texte)), None)


def motiv_restrictie(categorie: str) -> str:
    general = f"Categoria „{categorie}” e restricționată, iar publicul talentului poate include minori."
    return c.MOTIVE_RESTRICTIE.get(categorie, general)


def motiv_excludere(criterii: Criterii, talent: Talent) -> str | None:
    """Filtrele dure, aplicate înainte de scor."""
    if criterii.categorie_produs in c.CATEGORII_RESTRICTIONATE and public_cu_minori(talent):
        return motiv_restrictie(criterii.categorie_produs)
    if tema := tema_evitata(criterii.teme_evitate, talent):
        return f"Tema evitată de brand „{tema}” apare în conținutul talentului."
    return None


def riscuri(criterii: Criterii, talent: Talent) -> list[Risc]:
    """Riscurile nu exclud talentul și nu schimbă scorul: decizia rămâne la agenție."""
    rezultat = [
        Risc(tip="conflict_categorie", mesaj=MESAJ_CONFLICT, brand_existent=b.nume, categorie=b.categorie)
        for b in talent.branduri_vizibile
        if b.categorie == criterii.categorie_produs and b.categorie != c.CATEGORIE_NESPECIFICA
    ]
    rezultat += [Risc(tip="atentie_brand", mesaj=text) for text in talent.atentie_brand]
    if sursa_platformei_principale(talent) == "GTU":
        platforma = talent.platforma_principala.platforma
        mesaj = f"Cifrele platformei principale ({platforma}) vin din pagina GTU și pot fi vechi."
        rezultat.append(Risc(tip="date_vechi", mesaj=mesaj))
    if criterii.categorie_produs in c.CATEGORII_RESTRICTIONATE and public_cu_minori(talent) is None:
        rezultat.append(Risc(tip="public_necunoscut", mesaj="Public necunoscut pentru categorie restricționată."))
    return rezultat


def format_eur(suma: int) -> str:
    return f"{suma:,}".replace(",", ".")


def plaja_pret(nivel: str) -> PlajaPret:
    plaja = c.PLAJE_PRET[nivel]
    if plaja is None:
        return PlajaPret(
            min=None, max=None, moneda=c.MONEDA, premium_la_cerere=True,
            afisare=c.TEXT_PREMIUM, eticheta=c.ETICHETA_PRET,
        )
    minim, maxim = plaja
    return PlajaPret(
        min=minim, max=maxim, moneda=c.MONEDA, premium_la_cerere=False,
        afisare=f"{format_eur(minim)}–{format_eur(maxim)} {c.MONEDA}", eticheta=c.ETICHETA_PRET,
    )


def in_buget(buget: float | None, nivel: str) -> bool | None:
    """Bugetul acoperă minimul plajei nivelului; mega nu se încadrează niciodată (la cerere)."""
    if buget is None:
        return None
    plaja = c.PLAJE_PRET[nivel]
    return plaja is not None and buget >= plaja[0]


# --- Evaluarea ---


def evalueaza_talent(criterii: Criterii, talent: Talent) -> Evaluare:
    componente = {
        "valori": scor_valori(criterii.valori, criterii.ton, talent),
        "public": scor_public(criterii.varsta, criterii.interese, talent),
        "nisa": scor_nisa(criterii.categorii, talent),
        "buget": scor_buget(criterii.buget, talent.nivel),
        "platforme": scor_platforme(criterii.platforme, talent),
    }
    modificator = modificator_atentie(talent.tiktok_rata_vizualizare)
    scor = scor_total(componente, modificator)
    continut = [*talent.categorii_gtu, *talent.tip_continut]
    teme_brand, domeniu = teme(criterii.categorii), teme_domeniu(criterii)
    domeniu_comune = comune(domeniu, continut)
    return Evaluare(
        talent=talent,
        scor=scor_final(scor, sub_prag_nisa(domeniu, domeniu_comune)),
        componente=componente,
        modificator=modificator,
        valori_comune=comune(criterii.valori, [v.valoare for v in talent.valori]),
        categorii_comune=comune(criterii.categorii, [*talent.categorii_gtu, *talent.tip_continut]),
        riscuri=riscuri(criterii, talent),
        plaja=plaja_pret(talent.nivel),
        in_buget=in_buget(criterii.buget, talent.nivel),
        scor_brut=scor,
        teme_brand=teme_brand,
        teme_comune=comune(teme_brand, continut),
        teme_domeniu=domeniu,
        domeniu_comune=domeniu_comune,
    )


def evalueaza(criterii: Criterii, talente: list[Talent]) -> tuple[list[Evaluare], list[Exclus]]:
    """Talentele evaluate, de la scorul final cel mai mare, și cele excluse.

    La egalitate (ex. talentele plafonate la PLAFON_NISA) decide scorul dinainte de plafon, apoi ID-ul."""
    evaluari, excluse = [], []
    for talent in talente:
        if motiv := motiv_excludere(criterii, talent):
            excluse.append(Exclus(talent_id=talent.id, nume=talent.nume, motiv=motiv))
        else:
            evaluari.append(evalueaza_talent(criterii, talent))
    evaluari.sort(key=lambda e: (-e.scor, -e.scor_brut, e.talent.id))
    return evaluari, excluse


def alege_top(evaluari: list[Evaluare], limita: int, buget: float | None) -> list[Evaluare]:
    """Primele `limita`; dacă niciunul nu se încadrează în buget, ultimul e înlocuit cu cel mai bun care se încadrează."""
    top = evaluari[:limita]
    if buget is None or not top or any(e.in_buget for e in top):
        return top
    rezerva = next((e for e in evaluari[limita:] if e.in_buget), None)
    return top if rezerva is None else [*top[:-1], rezerva]
