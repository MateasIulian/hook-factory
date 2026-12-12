"""Ponderile, pragurile și plajele de preț ale potrivirii: doar valori, ușor de modificat."""

# Componentele scorului (însumează 1). Scorul final e pe scara 0–100.
PONDERI: dict[str, float] = {
    "valori": 0.35,
    "public": 0.25,
    "nisa": 0.15,
    "buget": 0.15,
    "platforme": 0.10,
}
VALOARE_NEUTRA = 0.5  # o componentă fără date (None) intră în scor cu atât, nu cu 0

# valori: 80% suprapunerea valorilor + 20% tonul comun
POND_VALORI_SUPRAPUNERE = 0.8
POND_VALORI_TON = 0.2
PONDERI_ORDINE_VALORI = (1.0, 0.7, 0.5)  # prima, a doua și a treia valoare a brandului

# public: 60% suprapunerea intervalelor de vârstă + 40% interesele comune
POND_PUBLIC_VARSTA = 0.6
POND_PUBLIC_INTERESE = 0.4

PRAG_URMARITORI = 10_000  # pe o platformă, ca ea să conteze la `platforme`

# Modificatorul de atenție (puncte pe scara 0–100), din tiktok_rata_vizualizare; null = 0
RATA_MARE = 1.0
BONUS_RATA_MARE = 5.0
RATA_MICA = 0.03
PENALIZARE_RATA_MICA = -3.0
MODIFICATOR_MAXIM = 5.0

# Pragul de nișă (v5.9): un talent fără nicio temă de domeniu comună cu brandul are scorul final plafonat.
# Temele nu includ categoriile generice de format sau platformă (le are aproape oricine; platformele contează separat)
CATEGORII_GENERICE = frozenset({"TikTok", "Content Creators", "Vloggers", "Celebrities", "clipuri_scurte", "vlog", "tv"})
NR_TEME_DOMENIU_REZERVA = 2  # fără `teme_domeniu` în profil (vechi sau de rezervă): primele teme din categorii_relevante
PLAFON_NISA = 44  # scorul final maxim al unui talent sub prag: cel mult „slabă”

# Calitatea potrivirii (v5.9), pe scorul final rotunjit
PRAG_CALITATE_BUNA = 60
PRAG_CALITATE_PARTIALA = 45
PRAG_COMPONENTA_SLABA = 0.5  # o componentă sub el apare în motivul calității
NOTA_CATALOG = "Catalogul demo nu are încă un talent foarte potrivit pentru acest brand."

# Filtrele dure
CATEGORII_RESTRICTIONATE = frozenset({"alcool", "pariuri", "tutun", "bauturi_energizante"})
# Motivul de excludere, acolo unde legea e explicită (altfel, motivul general din scorare.py)
MOTIVE_RESTRICTIE: dict[str, str] = {
    "bauturi_energizante": "Public estimat cu minori; vânzarea către minori e interzisă (Legea 42/2024)",
}
VARSTA_MAJORAT = 18
CUVANT_MINORI = "minori"  # mențiunea din atentie_brand
CATEGORIE_NESPECIFICA = "altele"  # nu produce conflict de categorie

# Plaje de preț orientative, EUR per livrabil: PLACEHOLDER, de validat cu echipa. mega = la cerere.
PLAJE_PRET: dict[str, tuple[int, int] | None] = {
    "micro": (150, 800),
    "mid": (800, 3_000),
    "macro": (3_000, 8_000),
    "mega": None,
}
MONEDA = "EUR"
ETICHETA_PRET = "Estimare orientativă de piață pe nivel, nu tarif GTU."
TEXT_PREMIUM = "Premium, la cerere"

# Bugetul la nivelul mega: fix, cu premium_la_cerere
PRAG_BUGET_MEGA = 8_000  # = maximul plajei macro
BUGET_MEGA = 0.5  # bugetul brandului ≥ PRAG_BUGET_MEGA
BUGET_MEGA_SUB_PRAG = 0.1  # bugetul brandului < PRAG_BUGET_MEGA

# Câte recomandări
LIMITA_IMPLICITA = 3
LIMITA_MAXIMA = 5

# Reach și CPM (nu intră în scor): vizualizările mediane TikTok × numărul de livrabile
NR_LIVRABILE_IMPLICIT = 3
NR_LIVRABILE_MAXIM = 50
NOTA_FARA_DATE = "date insuficiente"
NOTA_PE_TIKTOK = "estimare pe TikTok"

# Claude (claude -p), pe abonament
MODEL_CLAUDE = "claude-sonnet-5-5"
EFFORT_CLAUDE = "low"
TIMEOUT_APEL_S = 40  # pe apel
BUGET_TOTAL_S = 90  # pe cerere: după el, restul merge pe fallback
MIN_APEL_S = 15  # nu mai pornim un apel dacă au rămas mai puține secunde

# Citirea site-ului brandului
SITE_TIMEOUT_S = 8
SITE_MAX_OCTETI = 2 * 1024 * 1024
SITE_MAX_CARACTERE = 4_000
SITE_MIN_PARAGRAF = 40  # caractere: paragrafele mai scurte (meniuri, butoane) se sar

# Explicațiile de rezervă (fără Claude)
PRAG_MOTIV_REZERVA = 0.5  # o componentă intră în motivul din șablon de la acest scor
# conceptul de rezervă, pe platformă: formatul și livrabilele
CONCEPT_PE_PLATFORMA: dict[str, tuple[str, list[str]]] = {
    "instagram": ("Reel vertical de 15–30 s", ["1 Reel", "3 Stories"]),
    "tiktok": ("clip TikTok de 15–30 s", ["1 TikTok", "1 Story"]),
    "youtube": ("YouTube Short de 30–60 s", ["1 Short"]),
    "facebook": ("Reel Facebook de 15–30 s", ["1 Reel", "1 postare"]),
}
