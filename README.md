# Hook Factory: brand matching pentru Global Talent United

Hackstage.ai 2026 · Content & Production · echipa Hook Factory

**Demo live:** https://46.62.235.248:8080/brand-matching

## Problema
Brandurile mici și medii vor campanii cu influenceri, dar nu știu pe cine să aleagă, cât costă o colaborare și ce reach poate aduce. Agenția primește brief-uri incomplete și pierde timp cu propuneri care nu se potrivesc.

## Soluția
O platformă self-service. Brandul își introduce produsul, bugetul, publicul și platformele. Claude face profilul brandului, scorul calculat în cod alege 3 talente din catalogul GTU, iar pentru fiecare se arată:
- un scor de la 0 la 100, explicat pe componente;
- un concept de campanie, cu livrabile;
- reach-ul estimat, CPM-ul și un preț orientativ;
- riscurile: conflicte cu branduri existente și restricții legale.

Brandul trimite cererea, iar agenția o aprobă din panoul de agenție.

## Exemplu: FitHub Studio
Studio de fitness din București, buget de 5.000 €, public de 20–35 de ani, TikTok și Instagram.

| Talent | Scor | CPM TikTok | Observații |
|---|---|---|---|
| Verona Training | 81 · potrivire bună | 391 EUR | are brand propriu de antrenament, se verifică exclusivitatea |
| Mădălina Roza | 68 · potrivire bună | 77 EUR | cea mai rentabilă variantă |
| Carmen Fit | 68 · potrivire bună | date insuficiente | are brand propriu (carmenfit.club) |

## Cum se calculează scorul
- **Ponderi:** valori 35%, public 25%, nișă 15%, buget 15%, platforme 10%. O dată lipsă e tratată neutru (0,5): nici nu penalizează, nici nu favorizează.
- **Vocabular fix:** valorile brandului (alese de Claude) și ale talentelor vin din același vocabular fix, deci comparația o face codul și e repetabilă.
- **Modificator de atenție:** cel mult ±5 puncte, din rata de vizualizare pe TikTok.
- **Calitatea potrivirii:** bună de la 60 în sus, parțială între 45 și 59, slabă sub 45. Fără nicio temă comună cu domeniul brandului, scorul se oprește la 44.
- **Filtre legale:** la alcool, pariuri, tutun și băuturi energizante sunt excluse talentele al căror public poate include minori; pentru băuturile energizante, vânzarea către minori e interzisă de Legea 42/2024.
- **Buget:** dacă brandul dă un buget și catalogul are un talent care se încadrează în el, cel puțin un talent din top 3 se încadrează în buget.
- **Reach și CPM:** vizualizările mediane pe TikTok × numărul de livrabile; CPM-ul se calculează din mijlocul intervalului de preț. Sunt estimări orientative de piață, pe nivel, nu tarife GTU.

## Arhitectură
- **Site:** Laravel + React (Vite), cu formularul, rezultatele și panoul agenției.
- **Serviciul de matching (acest repo):** Python 3.12, FastAPI, Claude (Anthropic API; local poate rula și prin Claude Code).
- **Catalogul:** `data/talente.json`, 38 de talente GTU, doar cu date publice.
- **Contractul API:** `CONTRACT.md`. **Teste:** pytest, 395 de teste.

## Date și GDPR
Folosim doar date publice: profiluri publice și paginile GTU. Nu prelucrăm categorii speciale de date, iar catalogul nu conține minori. Cheile API stau doar în `.env`, pe server.

## Modul opțional: clipuri UGC
Pentru artiștii Global, tool-ul găsește hook-ul unei piese noi și generează clipuri scurte, în stil UGC, pentru TikTok și Instagram, împreună cu un raport de brand safety pe versuri. Modulul e experimental și nu face parte din demo-ul principal.

Stadiu: pipeline-ul rulează deocamdată local, pe Mac (Magnific prin conectorul MCP din Claude Code), și nu e încă integrat în site; pagina de video din site e o implementare separată. Următorul pas: legarea prin API-ul de worker al site-ului.

Exemple generate (personaje fictive, cu etichetă AI): https://drive.google.com/drive/folders/1BCYHb9wUFclqPB11crQJAgirU0xjDR4V

## Pornire locală
Cerințe: Python 3.12 și acces la Claude, fie prin Claude Code instalat și autentificat (serverul îl apelează ca `claude -p`), fie printr-o cheie `ANTHROPIC_API_KEY` în `.env`.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp -n .env.example .env                       # opțional: ANTHROPIC_API_KEY sau, dacă e nevoie, CLAUDE_CLI_PATH
.venv/bin/uvicorn app.main:app --port 8000
```

- Verificare: `http://localhost:8000/talente` întoarce catalogul, iar documentația interactivă e la `http://localhost:8000/docs`.
- Demo-ul pas cu pas, într-un alt terminal: `scripts/verifica_demo.sh` (cere `curl` și `jq`).
- Testele: `.venv/bin/python -m pytest -q` (Claude e simulat, deci nu se fac apeluri reale).
- Cererile demo se pun la loc cu `.venv/bin/python -m app.unelte.reseteaza_cereri`.
- Comenzile pentru Windows și publicarea pe server sunt mai jos, în „Documentație tehnică”.

## Documentație tehnică

Proiect pentru Hackstage 2026 (Global Records, 12–13.12.2026).

### Ce face
Un brand își descrie produsul, bugetul, publicul țintă și platformele dorite (opțional și site-ul).
Tool-ul îi recomandă 2–3 talente din catalogul **Global Talent United (GTU)** și îi explică de ce:

1. **Profilul brandului** (AI): valori, ton, public, categorii relevante, categoria produsului, teme de evitat.
   Brandul își poate confirma sau schimba valorile înainte de potrivire.
2. **Scor transparent** (cod, fără AI), pentru fiecare dintre cele 38 de talente: valori comune 35%, public 25%,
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

### Cum se pornește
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

### Pornire doar pentru potrivirea talentelor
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
   **Fără Claude Code** (de exemplu pe un server): pui `ANTHROPIC_API_KEY=` în `.env`. Apelurile către Claude
   merg atunci prin SDK-ul Anthropic (același model, aceeași schemă de răspuns, același timeout), plătite pe cheie.
   Cheia nu apare în loguri și nici în mesajele de eroare.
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

### Publicarea pe server
Serverul de potrivire a talentelor (`/opt/hook-factory-matching/`) primește proiectul de pe Mac, cu un singur script:
```bash
scripts/publica_server.sh --test   # doar arată ce s-ar urca (rsync --dry-run); pe server nu se schimbă nimic
scripts/publica_server.sh          # urcă proiectul, instalează pachetele noi și repornește serviciul
```
- Urcă prin rsync peste SSH, fără proprietari, permisiuni și timpii folderelor (`--omit-dir-times`: pe server,
  folderele nu sunt ale noastre și rsync ar ieși cu codul 23), apoi rulează pe server `.venv/bin/pip install anthropic==2.20.0`
  și `/commands/restart-hook-matching`. Se oprește la prima eroare.
- Pe server se instalează doar ce e nou pentru potrivire (`PACHETE_NOI` din script, acum `anthropic==2.20.0`).
  Restul bibliotecilor sunt deja acolo și nu se ating: nu se rulează `pip install -r requirements.txt`.
- Nu urcă niciodată: `.env`, `.venv/`, `.git/`, `__pycache__/`, `output/`, `piese/`, pozele personajului
  (`poze_personaj/`, `Poze Personaj/`), `Brand Maching/`, notele locale și datele de lucru din `data/`
  (`cereri.json`, cache-urile, fișierele `.lock`).
- Pe server, `.env` are `ANTHROPIC_API_KEY`: apelurile către Claude merg prin SDK, fără Claude Code. Scriptul nu atinge `.env`.
- Fișierele șterse pe Mac rămân pe server (scriptul nu folosește `--delete`).

### Mac-ul ca server de generare
Site-ul colegului (Laravel, pe alt laptop) apelează serverul de pe Mac pentru partea video
(`/piesa`, `/idei`, `/genereaza`, `/clipuri`). Generarea rulează pe Mac, cu Claude Code și cu connectorul Magnific
din contul Claude, deci Mac-ul trebuie să rămână pornit și treaz.

**1. `.env` pe Mac** (numele sunt și în `.env.example`):
```
HOOK_API_KEY=<cheie lungă, aleatorie>     # o generezi cu: openssl rand -hex 32
PUBLIC_BASE_URL=http://172.20.10.8:8000    # adresa Mac-ului în rețea sau URL-ul tunelului (pasul 3)
CORS_ORIGINS=http://<adresa-site-ului>      # adresa site-ului colegului; gol = orice adresă
```
- `POST /genereaza`, ruta care cheltuie credite Magnific, cere header-ul `X-API-Key` cu valoarea `HOOK_API_KEY`.
  Fără cheie sau cu cheie greșită răspunde `401`. Dacă `HOOK_API_KEY` lipsește din `.env`, ruta e închisă (`503`).
- Rutele de citire (`GET /clipuri/{job}`, fișierele din `/output/...`, `/talente`) rămân libere.
- `GET /clipuri/{job}` întoarce și `video_url` și `imagini_url`: URL-uri complete, construite din `PUBLIC_BASE_URL`
  (sau din adresa cererii, dacă lipsește), pe care site-ul le redă direct de pe alt laptop.
- Adresa Mac-ului în rețea: `ipconfig getifaddr $(route -n get default | awk '/interface:/{print $2}')`.
  Pe hotspotul unui iPhone e de forma `172.20.10.x`. Dacă se schimbă, actualizezi `PUBLIC_BASE_URL` și repornești serverul.

**2. Pornirea, cu Mac-ul ținut treaz:**
```bash
caffeinate -dims .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```
- `--host 0.0.0.0`: serverul ascultă în rețea, nu doar pe `localhost`.
- `caffeinate -dims`: Mac-ul nu adoarme (ecran, sistem, disc) cât timp rulează serverul. Ține laptopul la încărcător
  și cu capacul deschis: cu capacul închis, macOS adoarme oricum, în afară de cazul cu monitor extern.
- Fără `--reload`: cu el, serverul repornește la orice fișier salvat și oprește generările în curs, după ce creditele
  au fost deja cheltuite.
- La prima pornire, macOS poate întreba dacă Python are voie să primească conexiuni: alegi **Permite**.
- Verificare, de pe laptopul colegului: `curl http://172.20.10.8:8000/` întoarce `{"stare":"ok",…}`, iar
  `curl -X POST http://172.20.10.8:8000/genereaza` (fără cheie) întoarce `401`.

**3. Varianta cu tunel `cloudflared`** (dacă laptopurile nu sunt în aceeași rețea):
```bash
brew install cloudflared
cloudflared tunnel --url http://localhost:8000    # afișează un URL https://<ceva>.trycloudflare.com
```
- Pui URL-ul afișat în `PUBLIC_BASE_URL` (pe Mac) și în `HOOK_API_URL` (în Laravel), apoi repornești serverul.
- URL-ul tunelului rapid se schimbă la fiecare pornire a lui `cloudflared`: actualizezi ambele `.env`-uri.
- Tunelul e public: oricine are URL-ul ajunge la server. `/genereaza` e protejată de cheie, dar `/idei` și `/piesa`
  nu (folosesc abonamentul Claude și procesorul Mac-ului). Oprește tunelul (Ctrl+C) când nu-l folosești.
- Cloudflare închide cererile care durează peste ~100 s (eroarea `524`). `/genereaza` răspunde imediat și `/clipuri`
  e rapid, dar `/idei` și `/piesa` cu transcriere automată pot dura mai mult. În aceeași rețea nu există limita asta.

**4. Cheia în Laravel** (pe laptopul colegului). În `.env`:
```
HOOK_API_URL=http://172.20.10.8:8000
HOOK_API_KEY=<aceeași valoare ca HOOK_API_KEY de pe Mac>
```
În `config/services.php`:
```php
'hook' => [
    'url' => env('HOOK_API_URL'),
    'key' => env('HOOK_API_KEY'),
],
```
Apelul se face din controller, pe server, nu din JavaScript-ul paginii, ca cheia să nu ajungă în browser:
```php
use Illuminate\Support\Facades\Http;

$raspuns = Http::withHeaders(['X-API-Key' => config('services.hook.key')])
    ->post(config('services.hook.url').'/genereaza', ['idee_id' => $ideeId, 'etapa' => 'storyboard']);
```
- În pagină, clipul se redă direct din `video_url` (`<video src="…">`), iar imaginile din `imagini_url`.
- După orice schimbare în `.env`-ul Laravel: `php artisan config:clear`.
- Cheia se trimite colegului pe un canal privat, niciodată în repo sau în chatul de grup.

### Arhitectura pe scurt
Server FastAPI, fără bază de date: catalogul și cererile sunt fișiere JSON în `data/`.

| Parte | Unde | Ce face |
|---|---|---|
| Rute | `app/api/talente.py`, `app/api/cereri.py` | `GET /talente`, `GET /vocabular`, `POST /profil-brand`, `POST /potrivire-talente`, `/cereri` |
| Modele | `app/models/talente.py`, `app/models/cereri.py` | Pydantic, câmpurile necunoscute sunt respinse |
| Catalog | `data/talente.json`, `app/services/talente/catalog.py` | 38 de talente (backup-ul catalogului de 15: `data/talente_15_backup.json`, ignorat de git), validate pe vocabularul fix la prima încărcare |
| Profilul brandului | `app/services/talente/profil_brand.py`, `site.py` | site citit (opțional) + un apel Claude; cache persistent, ca același brand să primească același profil |
| Scor | `app/services/talente/scorare.py`, `config.py` | funcții pure, deterministe; ponderile și pragurile sunt în `config.py`; fără nicio temă de domeniu comună cu brandul (`teme_domeniu` din profil), scorul e plafonat la 44 |
| Calitatea potrivirii | `app/services/talente/calitate.py` | `buna` / `partiala` / `slaba` pe scorul final (60 / 45), motivul ei și nota cinstită când nicio recomandare nu e bună |
| Explicații | `app/services/talente/explicatii.py` | un singur apel Claude pentru toate talentele recomandate; cache persistent, ca același top să primească același text |
| Reach și CPM | `app/services/talente/reach.py` | funcții pure; nu intră în scor |
| Panoul agenției | `app/services/talente/cereri.py`, `stocare_cereri.py` | statusuri cu tranziții validate, statistici; scriere atomică, sub lock |

Dacă Claude nu răspunde, ruta nu cade: profilul și explicațiile au o variantă de rezervă din șabloane
(`generat_de: "fallback"`). Prima potrivire pentru un brand durează ~10–20 s; apoi profilul și explicațiile vin din cache
(`data/cache_*.json`, ignorate de git), deci același brand primește același răspuns în sub o secundă.
`reimprospateaza: true` le cere din nou AI-ului. Contractul complet al API-ului e în
[CONTRACT.md](CONTRACT.md), secțiunile 5 și 6. Partea video a proiectului (rutele 1–4) e parcată și nu e folosită în demo.

### Ce e estimat
- **Valorile și publicul talentelor**: estimări din bio-uri și conturi publice, marcate `estimat: true` în răspuns.
- **Prețurile**: plaje orientative de piață pe nivel (micro, mid, macro), nu tarife GTU; la nivelul mega, „Premium, la cerere”.
  Statisticile panoului arată cât de departe sunt de prețurile aprobate efectiv.
- **Reach-ul și CPM-ul**: vizualizările mediane TikTok (aproximative, din ~16 clipuri recente) × numărul de livrabile.
- **Urmăritorii**: citiți live pe 12.12.2026 sau luați din pagina GTU (cifre posibil vechi, semnalate ca risc).
- **Profilul brandului, motivele și conceptele** sunt generate de AI. Scorul și ordinea talentelor sunt calculate în cod.

### GDPR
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
