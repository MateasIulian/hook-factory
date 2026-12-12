# Hook Factory: potrivire influencer ↔ brand pe catalogul GTU

Proiect pentru Hackstage 2026 (Global Records, 12–13.12.2026).

## Ce face
Un brand își descrie produsul, bugetul, publicul țintă și platformele dorite (opțional și site-ul).
Tool-ul îi recomandă 2–3 talente din catalogul **Global Talent United (GTU)** și îi explică de ce:

1. **Profilul brandului** (AI): valori, ton, public, categorii relevante, categoria produsului, teme de evitat.
   Brandul își poate confirma sau schimba valorile înainte de potrivire.
2. **Scor transparent** (cod, fără AI), pentru fiecare dintre cele 15 talente: valori comune 35%, public 25%,
   nișă 15%, buget 15%, platforme 10%, plus un modificator din vizualizările TikTok. Fiecare componentă e vizibilă
   în răspuns, iar datele lipsă sunt tratate neutru, nu ca zero.
3. **Filtre și riscuri**: talentele cu public care poate include minori sunt excluse pentru alcool, pariuri, tutun
   și băuturi energizante (Legea 42/2024). Conflictele de categorie (talentul are deja un brand din aceeași categorie)
   și atenționările apar ca riscuri, de verificat cu agenția.
4. **Pentru fiecare talent recomandat**: motivul (AI, doar din datele catalogului), un concept de campanie
   (idee, format, platformă, livrabile), plaja de preț orientativă pe nivel și reach-ul estimat, cu cost pe
   1.000 de vizualizări. Recomandările se pot ordona după potrivire sau după rentabilitate.
5. **Panoul agenției GTU**: brandul trimite o cerere pentru un talent; agenția o discută, o aprobă cu prețul final
   sau o respinge. Statisticile arată pipeline-ul, talentele cele mai cerute și cât de aproape sunt estimările
   de preț de tarifele aprobate efectiv.

## Cum se pornește
Cerințe: macOS sau Linux, Python 3.12, [Claude Code](https://claude.com/claude-code) autentificat pe abonament
(serverul îl apelează ca `claude -p`, fără cheie API), plus `curl` și `jq` pentru scriptul de verificare.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000        # serverul; documentația interactivă e la http://localhost:8000/docs
scripts/verifica_demo.sh                          # într-un alt terminal: OK sau EROARE pe fiecare pas al demo-ului
```

- Cererile demo (3 branduri fictive) se pun la loc cu `.venv/bin/python -m app.unelte.reseteaza_cereri`.
- Testele: `.venv/bin/python -m pytest -q` (Claude e simulat în teste, deci nu se fac apeluri reale).
- Dacă `claude` nu e găsit automat, calea lui se pune în `.env`, la `CLAUDE_CLI_PATH` (vezi `.env.example`).

## Pornire doar pentru potrivirea talentelor
Pentru laptopul care rulează doar potrivirea brand ↔ talente și panoul agenției (fără partea video).
Rutele care merg: `/talente`, `/vocabular`, `/profil-brand`, `/potrivire-talente`, `/cereri`.
Rutele video (`/piesa`, `/idei`, `/genereaza`, `/clipuri`) nu sunt folosite aici și pot da eroare.

Ce trebuie:
1. **Python 3.12.**
2. **Claude Code instalat și logat** cu contul Claude (serverul îl apelează ca `claude -p`, pe abonament, fără cheie API):
   - Mac: `curl -fsSL https://claude.ai/install.sh | bash`
   - Windows (PowerShell): `irm https://claude.ai/install.ps1 | iex`
   - apoi rulezi o dată `claude` în terminal și te loghezi.
3. **`.env` minim**, în rădăcina proiectului. Fără chei Magnific, Pixabay sau ElevenLabs. Poate fi și gol; singura
   setare utilă e calea către Claude Code, dacă nu e găsit automat:
   ```
   CLAUDE_CLI_PATH=
   ```
   Serverul caută `claude` în PATH, apoi în locurile obișnuite de instalare (pe Windows `claude.exe`, apoi `claude.cmd`).
4. **Cele două fișiere de cache** (`cache_profiluri.json`, `cache_explicatii.json`) copiate în `data/`.
   Cu ele, brandurile din demo primesc profilul și explicațiile instant, fără apel la Claude.

**Mac:**
```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

**Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\uvicorn app.main:app --port 8000
```

Verificare: `http://localhost:8000/talente` întoarce catalogul; documentația interactivă e la `http://localhost:8000/docs`.
În aplicația Laravel: `HOOK_API_URL=http://localhost:8000`.

## Arhitectura pe scurt
Server FastAPI, fără bază de date: catalogul și cererile sunt fișiere JSON în `data/`.

| Parte | Unde | Ce face |
|---|---|---|
| Rute | `app/api/talente.py`, `app/api/cereri.py` | `GET /talente`, `GET /vocabular`, `POST /profil-brand`, `POST /potrivire-talente`, `/cereri` |
| Modele | `app/models/talente.py`, `app/models/cereri.py` | Pydantic, câmpurile necunoscute sunt respinse |
| Catalog | `data/talente.json`, `app/services/talente/catalog.py` | 15 talente, validate pe vocabularul fix la prima încărcare |
| Profilul brandului | `app/services/talente/profil_brand.py`, `site.py` | site citit (opțional) + un apel Claude; cache persistent, ca același brand să primească același profil |
| Scor | `app/services/talente/scorare.py`, `config.py` | funcții pure, deterministe; ponderile și pragurile sunt în `config.py` |
| Explicații | `app/services/talente/explicatii.py` | un singur apel Claude pentru toate talentele recomandate; cache persistent, ca același top să primească același text |
| Reach și CPM | `app/services/talente/reach.py` | funcții pure; nu intră în scor |
| Panoul agenției | `app/services/talente/cereri.py`, `stocare_cereri.py` | statusuri cu tranziții validate, statistici; scriere atomică, sub lock |

Dacă Claude nu răspunde, ruta nu cade: profilul și explicațiile au o variantă de rezervă din șabloane
(`generat_de: "fallback"`). Prima potrivire pentru un brand durează ~10–20 s; apoi profilul și explicațiile vin din cache
(`data/cache_*.json`, ignorate de git), deci același brand primește același răspuns în sub o secundă.
`reimprospateaza: true` le cere din nou AI-ului. Contractul complet al API-ului e în
[CONTRACT.md](CONTRACT.md), secțiunile 5 și 6. Partea video a proiectului (rutele 1–4) e parcată și nu e folosită în demo.

## Ce e estimat
- **Valorile și publicul talentelor**: estimări din bio-uri și conturi publice, marcate `estimat: true` în răspuns.
- **Prețurile**: plaje orientative de piață pe nivel (micro, mid, macro), nu tarife GTU; la nivelul mega, „Premium, la cerere”.
  Statisticile panoului arată cât de departe sunt de prețurile aprobate efectiv.
- **Reach-ul și CPM-ul**: vizualizările mediane TikTok (aproximative, din ~16 clipuri recente) × numărul de livrabile.
- **Urmăritorii**: citiți live pe 12.12.2026 sau luați din pagina GTU (cifre posibil vechi, semnalate ca risc).
- **Profilul brandului, motivele și conceptele** sunt generate de AI. Scorul și ordinea talentelor sunt calculate în cod.

## GDPR
- Catalogul conține **doar date publice**: nume de scenă, categorii, urmăritori publici, linkuri publice, rezumate de bio.
  Fără emailuri, telefoane, nume civile sau detalii despre familie; un test automat verifică asta.
- **Fără categorii speciale de date** (art. 9 GDPR: religie, etnie, sănătate, orientare, convingeri politice).
  Regula e scrisă explicit în fiecare prompt trimis lui Claude, împreună cu interdicția de a presupune ceva
  despre viața privată a unui talent dacă nu e în date.
- Panoul agenției salvează, în afară de datele brandului și ale talentului, doar un email de contact opțional,
  care nu apare în loguri. Datele demo sunt fictive (branduri inventate, emailuri pe domenii `.example`).
- **Panoul nu are autentificare în demo**: oricine ajunge la server poate citi cererile. Într-o versiune reală,
  panoul ar fi accesibil doar agenției, după autentificare.

Librăriile, tool-urile AI și părțile generate sau asistate de AI sunt în [TOOLS.md](TOOLS.md).
