# TOOLS.md: librării, tool-uri AI și contribuția AI

Cerință din regulamentul Hackstage. Se actualizează la fiecare librărie sau tool nou.

## Tool-uri AI
| Tool | Folosit pentru | Părți generate / asistate |
|---|---|---|
| Claude Code, mod non-interactiv `claude -p` (Claude Sonnet 5.5, abonament) | în aplicație: alege fragmentul și scrie cele 3 idei de poveste (`/idei`) | conținut generat de AI: ideile, personajele inventate, cadrele, textele de pe ecran |
| Claude Code, mod non-interactiv `claude -p` (Claude Sonnet 5.5, effort low, abonament) | în aplicație, potrivirea brand ↔ talente (`POST /potrivire-talente`, `POST /profil-brand`): profilul brandului (valori, ton, public, categorii, teme de evitat) și, pentru talentele recomandate, motivul și conceptul de campanie | text generat de AI: profilul brandului, motivele, conceptele. Scorul, ordinea talentelor, reach-ul și CPM-ul sunt calculate în cod, fără AI; prețurile sunt plaje fixe pe nivel |
| Whisper `large-v3-turbo` (OpenAI, open-source, rulat local prin faster-whisper) | în aplicație: transcrierea automată a versurilor, când lipsesc | text generat de AI (versuri transcrise), corectat de om înainte de folosire |
| Claude Code, mod non-interactiv `claude -p` (Claude Opus 5.5, abonament, citește imagini) | în aplicație: controlul de calitate după generarea video (3 cadre pe plan: mâini, fețe, obiecte, dubluri, continuitate) și promptul corectat pentru regenerare | verdict și prompturi generate de AI; regenerarea se face doar cu aprobarea omului |
| Magnific (connector MCP, prin `claude -p`), video image-to-video: Veo 3.1 (planurile naturale), Seedance 2.5 (momentul-cheie, planurile spectaculoase); Kling 2.5 / Seedance 2.0 doar în testul comparativ | în aplicație: planurile video ale clipului final (etapa film); sunetul generat de model se elimină | conținut generat de AI: toate planurile video; eticheta „AI” e arsă în clip |
| Magnific (connector MCP, prin `claude -p`), Nano Banana 2.1 + `images_character_sheet` | în aplicație, clipul „erou”: fotografia cu blitz a personajului (ghidul Magnific „Character Pipeline”) și foaia lui de personaj, folosite ca referințe la planuri | conținut generat de AI: personaj inventat; eticheta „AI” e arsă în clip |
| Magnific (connector MCP, prin `claude -p`), `audio_sfx_generate` | în aplicație, filmul legat: sunete de ambianță (ploaie, tren, uși) mixate încet sub muzică | sunete generate de AI |
| Magnific (connector MCP, prin `claude -p`), model de imagine Nano Banana 3 | în aplicație: imaginea personajului și câte o imagine pe cadru, 9:16 | conținut generat de AI: toate imaginile din clipuri (personaje inventate); eticheta „AI” e arsă în clip |
| Claude Code (Anthropic, model Claude Opus 5.5) | asistent de programare | cod server asistat de AI, revizuit și confirmat de echipă: `app/config.py`, `app/main.py`, `app/models/piesa.py`, `app/services/audio.py`, `app/services/stocare.py`, `app/api/piesa.py`, `app/models/idei.py`, `app/services/{fragment,aliniere,prompturi,claude,idei}.py`, `app/api/idei.py`, `app/models/montaj.py`, `app/services/{presete,grafica,montaj,clip}.py`, `app/services/{magnific,prompturi_imagini,generare,joburi}.py`, `app/models/job.py`, `app/models/baza.py`, `app/api/clipuri.py`, `app/api/acces.py` (cheia de acces, URL-urile complete, CORS), `app/hooks/o_singura_generare.py`, `app/services/{transcriere,piese}.py`, `app/unelte/importa_piese.py`, `app/services/film.py`, `app/unelte/regenereaza_planuri.py`, `app/services/aliniere_versuri.py`, `app/services/{taieturi,miscare_video,control_calitate}.py`, `app/models/control.py`, `app/unelte/{remonteaza,control_calitate}.py`, `app/services/inlantuire.py` (film legat), formatul `ugc` (rețeta de creator TikTok, prompturile de telefon, presetul de montaj), `tests/`, potrivirea brand ↔ talente și panoul agenției: `app/services/talente/` (toate fișierele, inclusiv `calitate.py`), `app/models/{talente,cereri}.py`, `app/api/{talente,cereri}.py`, `app/unelte/reseteaza_cereri.py`, `tests/talente/`, `scripts/verifica_demo.sh`, `scripts/publica_server.sh`; documentația `README.md`, `CONTRACT.md`, `TOOLS.md`, revizuită de echipă |

## Limbaje și librării
| Nume | Licență | Folosit pentru |
|---|---|---|
| Python 3.12 | PSF | limbajul serverului |
| FastAPI | MIT | API-ul HTTP |
| Uvicorn | BSD-3-Clause | serverul ASGI |
| python-multipart | Apache-2.0 | încărcarea fișierelor |
| Pydantic | MIT | modelele cererilor și răspunsurilor, validarea catalogului de talente, schemele JSON trimise lui Claude |
| pydantic-settings | MIT | setările din `.env` |
| librosa | ISC | analiza audio: tempo, beat-uri, energie; decodarea audio pentru Whisper |
| faster-whisper (+ CTranslate2) | MIT | rularea locală a modelului Whisper |
| NumPy | BSD-3-Clause | calcule pe semnal; mișcarea din video-uri (diferența dintre cadre) |
| soundfile (libsndfile) | BSD-3-Clause / LGPL | decodarea mp3 (prin librosa) |
| FFmpeg | LGPL/GPL | montajul clipului: tăieturi seci (concat), zoompan, grading, halation, grain, overlay, export H.264/AAC; cadrele pentru controlul de calitate |
| Pillow | MIT-CMU (HPND) | randarea textului de pe ecran, a etichetei „AI” și a placeholderelor |
| anthropic (Anthropic Python SDK) | MIT | apelurile către Claude cu cheie API (`ANTHROPIC_API_KEY`), pe serverul fără Claude Code: răspuns structurat după aceeași schemă Pydantic |
| httpx | BSD-3-Clause | descărcarea imaginilor generate; citirea site-ului brandului la potrivirea cu talentele |
| pytest | MIT | teste |
| cloudflared (opțional) | Apache-2.0 | tunel public spre serverul de pe Mac, când site-ul colegului nu e în aceeași rețea (README, „Mac-ul ca server de generare”) |
| curl | curl (tip MIT) | scriptul de verificare a demo-ului (`scripts/verifica_demo.sh`) |
| jq | MIT | același script: citirea răspunsurilor JSON |
| Ruff | MIT | linter, la refactorizare |

## Servicii externe
| Nume | Folosit pentru |
|---|---|
| ElevenLabs API | rezervă: sunete / efecte, dacă e nevoie |
| Magnific (plan Plus) | generarea imaginilor și a video-urilor prin connectorul MCP; fiecare generare consumă credite |
| Pixabay API | rezervă: clipuri video de stock, dacă generarea AI e prea lentă (licența Pixabay Content License) |

## Date
- Piesele de test: 5 piese Global Records (mp3 de pe canalele oficiale, permise doar pentru eveniment), cu versuri transcrise de Whisper și corectate de echipă.
- Modelul Whisper `large-v3-turbo` (MIT), descărcat de pe Hugging Face.
- Cererile demo ale panoului agenției (`data/cereri_demo.json`): 3 cereri de la branduri fictive, cu emailuri fictive pe domenii `.example`; conceptele de campanie din ele sunt generate de Claude la rularea de test. Cererile de lucru (`data/cereri.json`) nu intră în git.
- Catalogul de talente GTU (`data/talente.json`): 38 de talente, doar date publice de pe globaltalentunited.com și din conturile publice Instagram și TikTok (accesate pe 13.12.2026). Fără emailuri, telefoane, nume civile sau categorii speciale de date (art. 9 GDPR); valorile și publicul sunt estimări.
- Fonturi de sistem macOS: Arial Bold (text UGC, placeholdere) și Avenir Next Demi Bold (text cinematic).

## Note
- Tot codul a fost scris în timpul evenimentului, după 12.12.2026, ora 10:00.
