# TOOLS.md: librării, tool-uri AI și contribuția AI

Cerință din regulamentul Hackstage. Se actualizează la fiecare librărie sau tool nou.

## Tool-uri AI
| Tool | Folosit pentru | Părți generate / asistate |
|---|---|---|
| Claude Code, mod non-interactiv `claude -p` (Claude Sonnet 5.5, abonament) | în aplicație: alege fragmentul și scrie cele 3 idei de poveste (`/idei`) | conținut generat de AI: ideile, personajele inventate, cadrele, textele de pe ecran |
| Claude Code (Anthropic, model Claude Opus 5.5) | asistent de programare | cod server asistat de AI, revizuit și confirmat de echipă: `app/config.py`, `app/main.py`, `app/models/piesa.py`, `app/services/audio.py`, `app/services/stocare.py`, `app/api/piesa.py`, `app/models/idei.py`, `app/services/{fragment,aliniere,prompturi,claude,idei}.py`, `app/api/idei.py`, `app/models/montaj.py`, `app/services/{presete,grafica,montaj,clip}.py`, `tests/` |

## Limbaje și librării
| Nume | Licență | Folosit pentru |
|---|---|---|
| Python 3.12 | PSF | limbajul serverului |
| FastAPI | MIT | API-ul HTTP |
| Uvicorn | BSD-3-Clause | serverul ASGI |
| python-multipart | Apache-2.0 | încărcarea fișierelor |
| pydantic-settings | MIT | setările din `.env` |
| librosa | ISC | analiza audio: tempo, beat-uri, energie |
| NumPy | BSD-3-Clause | calcule pe semnal |
| soundfile (libsndfile) | BSD-3-Clause / LGPL | decodarea mp3 (prin librosa) |
| FFmpeg | LGPL/GPL | montajul clipului: zoompan, xfade, grading, overlay, export H.264/AAC |
| Pillow | MIT-CMU (HPND) | randarea textului de pe ecran, a etichetei „AI” și a placeholderelor |
| pytest | MIT | teste |
| Ruff | MIT | linter, la refactorizare |

## Servicii externe
| Nume | Folosit pentru |
|---|---|
| ElevenLabs API | rezervă: sunete / efecte, dacă e nevoie |
| Pixabay API | rezervă: clipuri video de stock, dacă generarea AI e prea lentă (licența Pixabay Content License) |

## Date
- Fonturi de sistem macOS (Arial Bold) pentru textul de pe ecran.

## Note
- Tot codul a fost scris în timpul evenimentului, după 12.12.2026, ora 10:00.
