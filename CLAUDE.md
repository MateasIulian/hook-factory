# Hook Factory: Hackstage 2026

## Proiectul
Hook Factory, la hackathonul Hackstage (Global Records, 12–13.12.2026).
Un tool care, dintr-o piesă a unui artist Global Records, creează automat un clip UGC de tip poveste, de 20, 40 sau 60 de secunde, gata de TikTok și Instagram (1080×1920). Opțional, clipul include natural un brand.

## Echipa
- Eu: serverul (Python, FastAPI).
- Colegul: interfața.
- Comunicăm prin `CONTRACT.md`, sursa de adevăr pentru rute și formate. Orice schimbare de rută trece întâi prin `CONTRACT.md`.

## Structura
- `app/api/`: rutele FastAPI.
- `app/services/`: logica (audio, Claude, Magnific, FFmpeg).
- `app/models/`: modelele Pydantic pentru cereri și răspunsuri.
- `app/config.py`: setările, citite din `.env`.
- `piese/`: piesele încărcate (nu intră în git).
- `output/`: clipurile generate (nu intră în git).
- `tests/`: teste pytest.

## Reguli de cod
- Cod curat și modular: funcții mici, type hints peste tot, fără cod duplicat.
- Logging clar, cu modulul `logging`, nu cu `print`.
- Refactorizăm pe parcurs.
- Simplu, fără arhitectură complicată.

## Reguli de lucru
- Discutăm fiecare funcție înainte s-o scrii. Aștepți confirmarea mea înainte de implementare.
- Testăm pas cu pas, incremental.

## Regulamentul hackathonului (obligatoriu)
- Niciun cod scris înainte de 12.12.2026, ora 10:00.
- Proiectul Arhivele Lumii se poate citi doar ca referință. Nu se copiază fișiere sau funcții.
- `TOOLS.md` se ține la zi cu librăriile, tool-urile AI și ce părți sunt generate sau asistate de AI.
- Personajele generate sunt inventate. Nu generăm chipul sau vocea niciunei persoane reale.
- Eticheta „AI” e arsă în fiecare clip.
- Cheile API stau doar în `.env`, niciodată în repo. `.env.example` conține doar numele variabilelor.

## Etapa următoare: dezvoltarea ideii (decisă 12.12, ~11:30, încă neimplementată)
- **Pauză de generare:** nu se generează nimic în Magnific până la o nouă decizie explicită.
- **Piese reale:** alegem piesele Global Records pentru demo, cu mp3-ul și versurile lor.
- **Formatele de clip:** le definim împreună (stiluri, durate, structură) înainte de cod.
- **Video în locul imaginilor, în doi pași:**
  1. **Storyboard pe imagini:** fluxul actual (personaj + câte o imagine pe cadru), ieftin, pentru aprobarea poveștii.
  2. **Video doar pe povestea aprobată:** image-to-video pornind de la imaginile din storyboard.
- Discutăm fiecare pas înainte de implementare.

## Termene
- Prima variantă (draft): azi, 12.12, între 20:00 și 22:00.
- Predarea: duminică, 13.12, la 10:00.
