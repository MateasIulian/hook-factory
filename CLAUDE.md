# Hook Factory: Hackstage 2026

## Proiectul
Hook Factory, la hackathonul Hackstage (Global Records, 12–13.12.2026).
Un tool care, dintr-o piesă a unui artist Global Records, creează automat un clip video scurt de tip poveste, cu aspect cinematic de film, de 20, 40 sau 60 de secunde, gata de TikTok și Instagram (1080×1920). Opțional, clipul include natural un brand.

## Echipa
- Eu: serverul (Python, FastAPI).
- Colegul: interfața.
- Comunicăm prin `CONTRACT.md`, sursa de adevăr pentru rute și formate. Orice schimbare de rută trece întâi prin `CONTRACT.md`.

## CONTRACT.md e înghețat la v5 (12.12, ~12:20)
Colegul construiește deja interfața pe el.
- Nu redenumi și nu șterge câmpuri sau rute.
- Dacă o schimbare e strict necesară: întreabă întâi și propune doar adăugiri opționale
  (câmpuri noi pe care interfața le poate ignora), compatibile cu ce există.
- Orice schimbare aprobată se marchează în `CONTRACT.md`, la secțiunea „Modificări”, ca s-o vadă colegul dintr-o privire.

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

## Formatele și fluxul (decise 12.12)
- **Cele 5 formate** (parametrul `format` la `/idei`): `mini_film`, `teaser_film`, `pov`, `dans_tranzitie`, `contrast_amuzant`.
  **Toate au aspect cinematic de film**; diferă doar tipul de poveste. Detaliile sunt în `CONTRACT.md` și în `app/services/prompturi.py`.
- **Reguli comune:** hook în primele 2 s; povestea pornește din versurile reale; momentul-cheie pe refren sau drop; eticheta AI vizibilă.
- **Rezultatul final e video, nu imagini cu mișcare.** Fluxul `/genereaza`, în două etape:
  1. **`storyboard`** (implementat): personaj + câte o imagine pe cadru (Nano Banana 3, 2k), plus un clip de previzualizare, pentru aprobare.
  2. **`film`** (de implementat): după aprobare, fiecare cadru devine video image-to-video, cu imaginea din storyboard
     ca prim cadru și cu `miscare` din idee ca prompt (mișcarea camerei + acțiunea personajului,
     ex. „travelling lent spre fața ei, ea întoarce capul spre fereastră”). Apoi montaj final pe beat, cu text și eticheta AI.
- **Test comparativ video, înainte de implementarea etapei `film`:** când avem piesele reale și un storyboard aprobat,
  un singur cadru cu **Kling 2.5 la 1080p** și cu **Seedance 2.0**. Costul se arată înainte.
  Estimări gratuite din 12.12 (5 s, 9:16): Kling 2.5 = 325 de credite la 1080p (~10 min), Seedance 2.0 = 3.500 la 1080p (~5 min).
- **Planuri video și tăieturi (decis 12.12):** nu generăm câte un video pe fiecare tăietură.
  - **Maximum 6 planuri video pe un clip de 20 s**, fiecare de ~5 s (12 pe 40 s, 18 pe 60 s). Un clip rămâne sub ~2.000 de credite.
  - Ritmul rapid de la `pov`, `dans_tranzitie` și `contrast_amuzant` vine din montaj: din fiecare video
    tăiem 2–3 momente diferite, pe beat (`cadre[].plan` + momentul din plan calculat în `app/services/clip.py`).
    La `mini_film` și `teaser_film`, fiecare plan apare o singură dată (vezi regulile de montaj, mai jos).
  - Storyboard-ul are o imagine pe plan (nu pe tăietură): cel mult (6 + personaj) × 65 = 455 de credite pe 20 s.

## Prioritatea (12.12, ~13:30): video cinematic de calitate de producție
- Imaginile (storyboard) sunt doar pas intermediar spre video.
- **Prompturile de imagine, stil cadru de film** (`app/services/prompturi_imagini.py`): personajul nu privește niciodată
  în cameră și e surprins în mijlocul acțiunii; 35mm sau anamorfic, profunzime de câmp mică, lumină motivată,
  contrast, atmosferă, compoziție de film, culori gradate. Referința personajului dă doar identitatea, nu poza.
- **Etapa `film` e implementată** (`app/services/film.py`): toate planurile storyboard-ului aprobat devin video
  în paralel (până la 6), cu imaginea planului ca prim cadru și `miscare` (tradusă în engleză) ca prompt;
  montajul final taie din video-uri pe beat. Modelul video se alege automat pe plan (vezi mai jos).
- **Generarea în Magnific** se face doar la cerere explicită, cu costul arătat înainte (`simulate_cost` e gratuit).
- **Planul de azi:** după testul Kling 2.5 / Seedance 2.0, film din cele mai bune 2–3 clipuri pentru draftul de la 20:00.

## Regia și modelele video (12.12, după-amiază)
- **`/idei` e regizor de videoclipuri** (`app/services/prompturi.py`): analiza piesei (atmosferă, energie, temă, ton potrivit),
  povestea din imaginile versurilor, structura hook → creștere → răsturnare → moment-cheie pe versul-cheie → final → titlu,
  public 18–30 de ani, locuri europene credibile, autoevaluare 1–5 cu rescriere o dată sub 4.
- **Modelul video se alege automat pe plan** (`film.modele_planuri`): Veo 3.1 la 720p pe planurile naturale,
  Seedance 2.5 la 720p pe momentul-cheie și pe cel mult un plan spectaculos. Sunetul modelului se elimină.

## Reguli de montaj și calitate (12.12, ~15:00, după primele două filme)
1. **Fără repetiții la `mini_film` și `teaser_film`:** fiecare plan într-o singură tăietură. La `pov`, `dans_tranzitie`,
   `contrast_amuzant` planurile pot reveni, dar niciodată cu același moment (ferestre care nu se suprapun).
2. **Tăieturi seci pe beat**, fără crossfade sau dublă expunere. Singura tranziție lină: fade-ul final spre negru.
3. **Nicio tăietură peste 5 s.** Din video-ul planului se alege fereastra cu cea mai multă mișcare (`miscare_video.py`).
   Dacă planurile nu acoperă tot clipul, imaginea se stinge mai devreme și titlul rămâne pe negru.
4. **Textele se potrivesc cu cadrul:** fiecare text stă pe planul peste care a fost scris.
5. **Titlul piesei la final**, la toate formatele.
6. **Control de calitate automat după generarea video** (`control_calitate.py`): 3 cadre pe plan + imaginea de start,
   verificate de Claude (mâini, degete, fețe, obiecte care apar sau dispar, dubluri, continuitatea accesoriilor).
   Planurile cu defecte se regenerează **o singură dată**, cu prompt corectat, **doar după aprobare și cu costul arătat înainte**.
7. **Fără prim-planuri cu mâini pe obiecte mici** (bilete, telefoane, ochelari ținuți în degete).
8. **Continuitatea accesoriilor:** fiecare plan spune explicit cine poartă ochelarii, pălăria, bandana și unde sunt.
- Regulile 1, 3, 4, 5 sunt în `app/services/taieturi.py` și se aplică la `/idei` și la fiecare montaj de film.
  Unelte: `python -m app.unelte.remonteaza <job>` (din video-urile existente, fără credite),
  `python -m app.unelte.control_calitate <job>` (raport + cost estimat, fără generare).

## Clipul „erou” (12.12, ~15:45): Irina Rimes, „Trenurile care nu opresc”, 30 s, 6 planuri
- Ideea `i_2cfe63c8`, fragmentul 87,45–117,45 s (versul despre tren la 19 s = planul 5, refrenul pe planul 6).
- **Regie pe idee** (`IdeeSalvata.regie`, intern, nu e în contract): 2 variante pe imaginea fiecărui plan
  (controlul de calitate o alege), modelul video pe plan (Seedance 2.5 pe 1, 5, 6; Veo 3.1 pe 2, 3, 4),
  personajul după **ghidul Magnific „Character Pipeline”** (persoană obișnuită): fotografie cu blitz pe perete gri
  (`imagen-nano-banana-2-1`, 2:3, 2 variante), apoi `images_character_sheet`; planurile primesc ambele ca referințe.
- Ghidurile Magnific citite sunt în `output/ghiduri/ghiduri_magnific.json`.
- Filmul doar după aprobarea storyboard-ului, cu costul arătat înainte.

## Formatul ugc (12.12; adăugire în CONTRACT.md, v5.6 și v5.7)
- **O singură filmare continuă de telefon, de cel mult 10 s** (1 plan, fără montaj de cadre și fără multi-shot), cu hook-ul
  piesei pe fundal; camera se mișcă doar natural, cum filmează omul.
- **Potrivirea cu piesa prin atmosferă, nu prin versuri;** vârful acțiunii cade pe hook. Autoevaluarea are criteriul
  `potrivire_piesa`: dacă clipul ar merge la fel pe o piesă tristă sau pe rap agresiv, conceptul se rescrie.
- Text: un singur hook (max. 2 rânduri), pe ecran până la ultimele 2 s; titlul „Artist – Titlu” (`artist.txt` lângă piesă)
  apare **doar în ultimele 2 s**.
- **Controlul de calitate al textului** (`text_fete.py`): Claude găsește fețele în cadrele clipului fără text; dacă textul
  acoperă o față, se mută automat în prima zonă liberă (sus, jos-mijloc, mijloc), niciodată în ultimele 20% (interfața TikTok).
- Remontaj fără credite (zoom digital opțional, crop lipit sus): `python -m app.unelte.remonteaza_ugc <idee> <video> <iesire>`.
- Realism de telefon (`STIL_TELEFON`, `SISTEM_IMAGINI_UGC`, `SISTEM_VIDEO_UGC`), montaj fără film look (presetul `ugc`).
- **Mâncarea și obiectele românești se descriu vizual în prompt**, nu doar cu numele (ex. sarmalele = rulouri în foi de
  varză murată, în sos de roșii): modelele de imagine și video nu le cunosc (12.12, „colțunașii” din „Pachetul de acasă”).
- Comparația de modele (Veo 3.1, Seedance 2.5, Gemini Omni 1.2 Flash): `python -m app.unelte.compara_modele`.

## Termene
- Prima variantă (draft): azi, 12.12, între 20:00 și 22:00.
- Predarea: duminică, 13.12, la 10:00.
