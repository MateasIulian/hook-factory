# CONTRACT.md: interfață ↔ server (v5)

Sursa de adevăr pentru rute și formate. Orice schimbare se discută și se face întâi aici.
Până e gata serverul, interfața folosește exemplele de mai jos ca date false.

> **Înghețat la v5.** Nu se redenumesc și nu se șterg câmpuri sau rute. Se pot adăuga doar câmpuri opționale,
> compatibile cu ce există, și numai după aprobare. Fiecare apare mai jos, la „Modificări”.

## Modificări după înghețarea v5
| Data | Unde | Ce | Ce trebuie să facă interfața |
|---|---|---|---|
| 12.12 | `POST /piesa`, câmpul `versuri` | **Devine opțional.** Dacă lipsește sau e gol, serverul transcrie versurile automat (Whisper) și le salvează. | Nimic. Poate trimite versuri ca înainte. Dacă nu le trimite, răspunsul durează mai mult (~1 min). |
| 12.12 | `POST /idei`, răspuns: `fragment.versuri` | **Câmp nou, opțional:** versurile care se aud în fragment, `[{ "de_la", "pana_la", "text" }]`, timpi relativi la începutul clipului. Listă goală dacă fragmentul e instrumental. | Nimic; îl poate ignora sau afișa. |
| 12.12 | `POST /idei`, răspuns: `idei[].cadre[].vers` | **Câmp nou, opțional:** versul care se aude în tăietură; `""` pe părțile instrumentale. `fragment.moment_cheie` cade acum pe versul-cheie al refrenului, când fragmentul are versuri. | Nimic; îl poate ignora sau afișa. |

Exemplu pentru cele două câmpuri noi de la `/idei`:
```json
"fragment": {
  "start": 116.8, "final": 136.8, "motiv": "…", "moment_cheie": 7.6,
  "versuri": [
    { "de_la": 0.4, "pana_la": 2.3, "text": "Paharul e cu venin" },
    { "de_la": 7.6, "pana_la": 10.0, "text": "Da, hop, hop, hop, hop, hop" }
  ]
},
"cadre": [
  { "de_la": 0.0, "pana_la": 2.3, "plan": 1, "vers": "Paharul e cu venin" },
  { "de_la": 12.1, "pana_la": 20.0, "plan": 4, "vers": "" }
]
```

## Reguli generale
- Server: `http://localhost:8000`. CORS e deschis pentru interfață.
- Format: JSON, cu excepția `POST /piesa`, care e `multipart/form-data`.
- Timpii sunt în **secunde** (număr zecimal).
- Valori permise pentru `durata`: **`20 | 40 | 60`**.
- Valori permise pentru `format`: **`mini_film | teaser_film | pov | dans_tranzitie | contrast_amuzant`**.
  Toate au aspect cinematic de film; diferă doar tipul de poveste (vezi `/idei`).
- ID-urile sunt texte cu prefix: piese `p_…`, idei `i_…`, joburi `j_…`.
- Fișierele generate (clipuri, imagini) se descarcă de la URL-urile relative din răspunsuri,
  de exemplu `http://localhost:8000/output/j_cd34/clip.mp4`.

### Erori (la toate rutele)
Cod HTTP 4xx/5xx, cu corpul:
```json
{ "detail": "Fișierul trebuie să fie mp3." }
```
- `400`: date greșite (fișier care nu e mp3, versuri goale, estimare peste limita de credite).
- `404`: piesă, idee sau job inexistent.
- `422`: câmp lipsă sau valoare nepermisă (de exemplu `durata: 30` sau `format: "vlog"`).
- `500`: eroare internă.
- `501`: etapă încă neimplementată (`/genereaza` cu `etapa: "film"`).
- `502`: generarea ideilor cu Claude a eșuat. Se poate reîncerca.

## Fluxul
1. `POST /piesa`: încarci mp3-ul, versurile și, opțional, titlul. Primești `piesa_id`.
2. `POST /idei`: trimiți `piesa_id`, `durata`, `format` și, opțional, `brand`. Primești fragmentul ales și 3 idei.
3. `POST /genereaza` cu `etapa: "storyboard"`: o imagine pe plan, plus un clip de previzualizare. Arăți imaginile pentru aprobare.
4. `POST /genereaza` cu `etapa: "film"` *(urmează)*: fiecare plan devine un video de ~5 s, cu imaginea din storyboard ca prim cadru. Montajul taie din ele pe beat. Rezultatul e clipul final.
5. `GET /clipuri/{job}`: întrebi la fiecare 2–3 secunde până când `stare` e `gata` sau `eroare`.

---

## 1. `POST /piesa`: încarcă piesa
Salvează mp3-ul, versurile și titlul și analizează audio (tempo, beat-uri, energie), ca `/idei` să fie rapid.

**Cerere:** `multipart/form-data`

| Câmp | Tip | Obligatoriu | Descriere |
|---|---|---|---|
| `fisier` | fișier mp3 | da | piesa |
| `versuri` | text | nu *(vezi „Modificări”)* | versurile, lipite ca text; dacă lipsesc, serverul le transcrie automat |
| `titlu` | text | nu | titlul piesei; implicit, numele fișierului fără `.mp3`. Apare la finalul formatului `teaser_film`. |

Exemplu cu curl:
```bash
curl -X POST http://localhost:8000/piesa \
  -F "fisier=@suna-ma.mp3" \
  -F "titlu=Sună-mă" \
  -F "versuri=Strofa 1...
Refren..."
```

**Răspuns `200`:**
```json
{
  "piesa_id": "p_ab12",
  "titlu": "Sună-mă",
  "durata_piesa": 184.5,
  "bpm": 124.0
}
```

---

## 2. `POST /idei`: alege fragmentul și propune 3 idei de poveste
**Cerere:**
```json
{
  "piesa_id": "p_ab12",
  "durata": 20,
  "format": "mini_film",
  "brand": {
    "nume": "Fresh Cola",
    "descriere": "răcoritoare la doză, pentru vară și ieșiri cu prietenii",
    "poza_url": null
  }
}
```
- `format`, toate cu aspect cinematic de film:
  - `mini_film`: poveste cu personaj, legată de sensul versurilor; început → tensiune → eliberare pe refren; cadre de 4–5 s.
  - `teaser_film`: stil trailer, replici scurte pe ecran („Într-o lume în care…”), tăieturi pe beat; ultimul text e titlul piesei.
  - `pov`: situație în care se regăsește oricine; text POV mare la început; emoția sau poanta pe refren; cadre de 1–3 s.
  - `dans_tranzitie`: pentru piese ritmate; schimbări de loc, outfit sau cadru pe beat; energie de petrecere.
  - `contrast_amuzant`: piesă dramatică sau romantică peste o situație banală sau absurdă; gluma stă în situație și text, nu în expresia personajului; punchline-ul pe refren; nu râdem niciodată de artist sau de piesă.
- **Reguli comune:**
  - hook în primele 2 s;
  - povestea pornește din versurile reale;
  - momentul-cheie cade pe refren sau drop;
  - eticheta AI e vizibilă, pusă automat la montaj.
- `brand` e opțional: lipsește sau e `null` pentru clipul fără brand. `brand.nume` e obligatoriu când există brand. `brand.poza_url` e rezervat, încă nefolosit.

**Răspuns `200`:**
```json
{
  "piesa_id": "p_ab12",
  "durata": 20,
  "format": "mini_film",
  "fragment": {
    "start": 102.1,
    "final": 122.1,
    "motiv": "Fragmentul prinde intrarea refrenului „Hai, sună-mă o dată”.",
    "moment_cheie": 7.3
  },
  "idei": [
    {
      "idee_id": "i_ef56",
      "titlu": "Lumina de pe hol",
      "rezumat": "O tânără lasă lumina aprinsă pe hol, așteptând un telefon; pe refren se hotărăște să sune ea.",
      "personaj": "Ana, 25 de ani, păr castaniu ondulat până la umeri, pulover crem, apartament vechi cu lampă caldă",
      "planuri": [
        {
          "descriere": "Plan larg pe holul îngust, noaptea; Ana stă pe podea, sub lampă.",
          "miscare": "travelling lent spre ea, ea își ridică privirea spre ușă"
        },
        {
          "descriere": "Prim-plan: fața Anei luminată de ecranul telefonului.",
          "miscare": "cameră fixă, ea scrie și șterge un mesaj, apoi lasă telefonul jos"
        },
        {
          "descriere": "Ana pe balcon, cu telefonul la ureche, orașul noaptea în spate.",
          "miscare": "zoom lent spre fața ei, ea închide ochii și zâmbește"
        }
      ],
      "cadre": [
        { "de_la": 0.0,  "pana_la": 4.8,  "plan": 1 },
        { "de_la": 4.8,  "pana_la": 7.3,  "plan": 2 },
        { "de_la": 7.3,  "pana_la": 9.7,  "plan": 1 },
        { "de_la": 9.7,  "pana_la": 12.1, "plan": 2 },
        { "de_la": 12.1, "pana_la": 20.0, "plan": 3 }
      ],
      "text_ecran": [
        { "de_la": 0.0, "pana_la": 2.0, "text": "Poate azi sun eu." }
      ]
    }
  ]
}
```
Câmpuri:
- `fragment.moment_cheie`: secunda de la începutul clipului cu cel mai mare salt de energie, adică intrarea refrenului sau drop-ul. Momentul-cheie al poveștii cade acolo.
- `planuri`: planurile video, **maximum 6 pe 20 s** (12 pe 40 s, 18 pe 60 s). Fiecare devine o imagine în storyboard și apoi un singur video de ~5 s.
  - `planuri[].descriere`: imaginea de start a planului, adică imaginea din storyboard.
  - `planuri[].miscare`: mișcarea camerei și acțiunea personajului pe ~5 s, adică promptul video pentru etapa `film`.
- `cadre`: tăieturile din montaj, pe beat. `cadre[].plan` e numărul planului din `planuri`, de la 1. La formatele rapide (`pov`, `dans_tranzitie`, `contrast_amuzant`), un plan apare în 2–3 tăieturi, din momente diferite ale video-ului său. Ritmul vine din montaj, nu din mai multe video-uri.
- Timpii din `cadre` și `text_ecran` sunt **relativi la începutul clipului** (de la 0 la `durata`). Tăieturile acoperă tot clipul, fără goluri, și sunt aliniate la beat-uri, ca și apariția textelor.
- Personajele sunt **inventate**. Cu `brand`, produsul apare natural în 1–2 cadre, nu ca reclamă, fără fața artistului.
- Răspunsul durează de obicei 40–80 s: interfața trebuie să afișeze un indicator de încărcare.

---

## 3. `POST /genereaza`: pornește o etapă de generare
Două etape, una după alta:

| `etapa` | Ce face | Stare |
|---|---|---|
| `storyboard` (implicit) | o imagine a personajului + câte o imagine pe plan, plus un clip de previzualizare montat din ele, pentru aprobarea poveștii | **implementat** |
| `film` | pe storyboard-ul aprobat: fiecare plan devine un video image-to-video de ~5 s, cu imaginea din storyboard ca prim cadru și `miscare` ca prompt; apoi montajul final taie din ele pe beat, cu text și eticheta AI | **urmează**, acum răspunde `501` |

**Cerere, storyboard:**
```json
{ "idee_id": "i_ef56", "etapa": "storyboard" }
```

**Cerere, film** *(urmează)*:
```json
{ "idee_id": "i_ef56", "etapa": "film", "storyboard_job": "j_cd34" }
```
Trimiterea lui `storyboard_job` înseamnă aprobarea storyboard-ului.

**Răspuns `200`:**
```json
{ "job": "j_cd34", "credite_estimate": 325 }
```
- `credite_estimate` la storyboard: (personaj + nr. de planuri) × 65 de credite (Nano Banana 3, 2k), deci cel mult 455 pe 20 s. Personajul nu se mai plătește dacă ideea a mai fost generată.
- La film (urmează): un video pe plan, deci cel mult 6 video-uri pe 20 s (~1.950 de credite cu Kling 2.5 la 1080p).
- **`400`** dacă estimarea depășește limita pe job (implicit 2.500 de credite). Atunci nu pornește nimic.
- `404` dacă ideea nu există.
- `501` pentru `etapa: "film"`, până e implementată.
- Generarea durează câteva minute: interfața întreabă `GET /clipuri/{job}` la fiecare 2–3 s.

---

## 4. `GET /clipuri/{job}`: starea și rezultatul
Exemplu: `GET http://localhost:8000/clipuri/j_cd34`

**Răspuns `200`, în lucru:**
```json
{
  "job": "j_cd34",
  "idee_id": "i_ef56",
  "tip": "storyboard",
  "stare": "in_lucru",
  "progres": 40,
  "etapa": "generez planurile 2/4",
  "video": null,
  "imagini": [],
  "cost_credite": null,
  "eroare": null
}
```

**Răspuns `200`, storyboard gata:**
```json
{
  "job": "j_cd34",
  "idee_id": "i_ef56",
  "tip": "storyboard",
  "stare": "gata",
  "progres": 100,
  "etapa": "gata",
  "video": "/output/j_cd34/clip.mp4",
  "imagini": [
    "/output/j_cd34/plan_01.jpg",
    "/output/j_cd34/plan_02.jpg",
    "/output/j_cd34/plan_03.jpg"
  ],
  "cost_credite": 325,
  "eroare": null
}
```

**Răspuns `200`, eroare:**
```json
{
  "job": "j_cd34",
  "idee_id": "i_ef56",
  "tip": "storyboard",
  "stare": "eroare",
  "progres": 80,
  "etapa": "montaj",
  "video": null,
  "imagini": [],
  "cost_credite": 325,
  "eroare": "FFmpeg a eșuat la montaj."
}
```

Câmpuri:
- `tip`: `storyboard | film`.
- `stare`: `in_lucru | gata | eroare`.
- `progres`: 0–100.
- `etapa`: text scurt de afișat în interfață, în ordine:
  - `verific creditele`
  - `generez personajul`
  - `generez planurile k/N`
  - `montaj`
  - `calculez costul`
  - `gata`
- `video`: la storyboard, clipul de previzualizare din imagini; la film, clipul final.
- `imagini`: la storyboard, câte o imagine pe plan, în ordinea din `planuri`, pentru aprobare.
- `cost_credite`: creditele Magnific taxate efectiv. E completat la `gata` și, dacă s-a consumat ceva, și la `eroare`. Dacă nu se poate citi, rămâne `null`.

---

## Istoric
- **v5:** ideile au `planuri` (max. 6 pe 20 s, câte un video de ~5 s) și `cadre` (tăieturi pe beat, cu `plan`); `descriere` și `miscare` trec pe plan; storyboard-ul are o imagine pe plan.
- **v4:**
  - `format` ia locul lui `stil`, cu 5 valori, toate cinematic;
  - `/piesa` acceptă `titlu` și îl întoarce;
  - `fragment.moment_cheie` și `cadre[].miscare` la `/idei`;
  - `/genereaza` are `etapa` (`storyboard` | `film`) și `storyboard_job`;
  - `/clipuri` are `tip` și `imagini`;
  - eroarea `501`.
- **v3:**
  - `cost_lei` devine `cost_credite`;
  - `/genereaza` întoarce și `credite_estimate` și dă `400` peste limita pe job;
  - `video` e `/output/<job>/clip.mp4`;
  - lista etapelor.
- **v2:** câmpul `stil` (`cinematic | ugc`) la `/idei`, eroarea `502` pentru generarea ideilor.
- **v1:**
  - fragmentul se alege la `/idei`;
  - 3 idei, un job = un clip;
  - brandul are nume + descriere + `poza_url` (opțional, rezervat);
  - `idee_id` e unic;
  - `text_ecran` are `de_la` / `pana_la`.
- **v0:** ciorna inițială.
