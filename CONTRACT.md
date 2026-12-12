# CONTRACT.md: interfață ↔ server (v5)

Sursa de adevăr pentru rute și formate. Orice schimbare se discută și se face întâi aici.
Până e gata serverul, interfața folosește exemplele de mai jos ca date false.

> **Înghețat la v5.** Nu se redenumesc și nu se șterg câmpuri sau rute. Se pot adăuga doar câmpuri opționale,
> compatibile cu ce există, și numai după aprobare. Fiecare apare mai jos, la „Modificări”.

> **Partea video e parcată, nefolosită în demo:** „Fluxul” și rutele 1–4 (`POST /piesa`, `POST /idei`,
> `POST /genereaza`, `GET /clipuri/{job}`). Rămân în server și în contract, neschimbate. Demo-ul folosește
> secțiunile 5 (potrivirea brand ↔ talente) și 6 (panoul agenției).

## Modificări după înghețarea v5
| Data | Unde | Ce | Ce trebuie să facă interfața |
|---|---|---|---|
| 12.12 | `POST /piesa`, câmpul `versuri` | **Devine opțional.** Dacă lipsește sau e gol, serverul transcrie versurile automat (Whisper) și le salvează. | Nimic. Poate trimite versuri ca înainte. Dacă nu le trimite, răspunsul durează mai mult (~1 min). |
| 12.12 | `POST /idei`, răspuns: `fragment.versuri` | **Câmp nou, opțional:** versurile care se aud în fragment, `[{ "de_la", "pana_la", "text" }]`, timpi relativi la începutul clipului. Listă goală dacă fragmentul e instrumental. | Nimic; îl poate ignora sau afișa. |
| 12.12 | `POST /idei`, răspuns: `idei[].cadre[].vers` | **Câmp nou, opțional:** versul care se aude în tăietură; `""` pe părțile instrumentale. `fragment.moment_cheie` cade acum pe versul-cheie al refrenului, când fragmentul are versuri. | Nimic; îl poate ignora sau afișa. |
| 12.12 (v5.1) | `GET /talente` | **Rută nouă:** catalogul de talente GTU (fără date interne). Vezi secțiunea 5. | Nimic obligatoriu; o poate folosi pentru lista de talente. |
| 12.12 (v5.1) | `POST /potrivire-talente` | **Rută nouă:** din datele unui brand (produs, buget, public, platforme), profilul brandului și 2–3 talente recomandate, cu scor transparent, motiv, concept de campanie, plajă de preț orientativă și riscuri. Vezi secțiunea 5. | Nimic obligatoriu; ecranul nou de potrivire. Răspunsul durează ~20–90 s: indicator de încărcare. |

| 12.12 (v5.2) | `POST /potrivire-talente`, cerere: `nr_livrabile`, `ordonare` | **Câmpuri noi, opționale:** `nr_livrabile` (1–50, implicit 3), pentru estimarea de reach; `ordonare`: `potrivire` (implicit) sau `rentabilitate` (CPM crescător, `null` la final). Vezi 5.3. | Nimic; le poate trimite sau nu. |
| 12.12 (v5.2) | `POST /potrivire-talente`, răspuns: `recomandari[].reach` | **Câmp nou, opțional:** reach estimat pe TikTok și cost pe 1.000 de vizualizări (CPM). Nu intră în scor. Vezi 5.3. | Nimic; îl poate ignora sau afișa. |
| 12.12 (v5.2) | `POST /profil-brand` | **Rută nouă:** doar profilul brandului, pentru ecranul în care brandul își confirmă valorile. Vezi 5.4. | Nimic obligatoriu. |
| 12.12 (v5.2) | `POST /potrivire-talente`, `excluse` | **Fără câmpuri schimbate**, doar regulile de excludere: tema evitată se caută doar în subiectul atenționărilor (textul dinaintea „:”), iar `bauturi_energizante` devine categorie restricționată (Legea 42/2024). | Nimic. |

| 12.12 (v5.3) | `GET /vocabular` | **Rută nouă:** valorile, tonurile și categoriile de brand permise (ex. pentru ecranul de confirmare a valorilor). Vezi 5.5. | Nimic obligatoriu. |
| 12.12 (v5.3) | `/cereri` (5 rute) | **Rute noi:** panoul agenției GTU: brandul trimite o cerere pentru un talent, agenția o discută, o aprobă cu preț sau o respinge; statistici. Cod nou: `409` pentru o schimbare de status nepermisă. Vezi secțiunea 6. | Nimic obligatoriu; ecranul nou al agenției. |

| 12.12 (v5.4) | `POST /profil-brand`, `POST /potrivire-talente`, cerere: `reimprospateaza` | **Câmp nou, opțional** (implicit `false`): `true` ocolește cache-ul de profiluri și îl suprascrie cu un profil nou. Cache-ul e acum persistent (rămâne și după repornirea serverului): același brand primește mereu același profil. | Nimic; îl poate folosi pentru un buton „Refă profilul”. |
| 12.12 (v5.4) | `POST /potrivire-talente`, răspuns: `recomandari[].reach.afisare_principala` | **Câmp nou:** `false` dacă brandul a trimis `platforme_dorite` fără TikTok. Ordonarea după rentabilitate nu se schimbă. Vezi 5.3. | Când e `false`, arată reach-ul doar ca notă gri. |
| 12.12 (v5.4) | rutele 1–4 | Marcate „parcate, nefolosite în demo”. Nimic schimbat. | Nimic. |
| 12.12 (v5.5) | `POST /potrivire-talente` | **Fără câmpuri noi.** Motivele și conceptele intră și ele într-un cache persistent (după profilul brandului, datele brandului și talentele din top, în ordine). Același brand primește același text, în sub o secundă. `reimprospateaza: true` ocolește și acest cache. | Nimic. |

| 12.12 (v5.6) | `POST /idei`, cerere: `format` | **Valoare nouă: `ugc`.** Un clip de telefon care pare filmat de un tânăr real (nu reclamă, nu film): text hook „POV: …” de la 0 s, 3 cadre cu reacții sau gesturi simple (o acțiune pe cadru, fără lip-sync), poanta pe versul hook-ului; imagine ca de telefon (fără film look), text TikTok alb cu contur negru în zona sigură de sus, maximum 2 rânduri. La `ugc`, clipul are mereu **20 s și 3 planuri** (răspunsul are `durata: 20`, oricare ar fi `durata` trimisă). Câmpurile răspunsului și rutele `/genereaza`, `/clipuri` nu se schimbă; celelalte formate rămân la fel. | Nimic obligatoriu; poate oferi `ugc` în lista de formate. |
| 12.12 (v5.7) | `POST /idei`, `format: "ugc"` | **Se schimbă doar adăugirea din v5.6:** clipul `ugc` e acum o singură filmare continuă de telefon, de **10 s, cu 1 plan și 1 tăietură** (răspunsul are `durata: 10`, oricare ar fi `durata` trimisă). Potrivirea cu piesa e prin atmosferă, vârful acțiunii cade pe hook; un singur text (hook-ul) și, la final, titlul cu artistul („Artist – Titlu”). Celelalte formate și câmpuri nu se schimbă. | Nimic obligatoriu. |
| 12.12 (v5.8) | `POST /genereaza`, header `X-API-Key` | **Cheie de acces pe ruta care cheltuie credite.** Cererea trimite header-ul `X-API-Key` cu cheia primită de la server (`HOOK_API_KEY` din `.env`-ul serverului). Fără cheie sau cu cheie greșită: `401`; dacă serverul nu are cheie configurată: `503`. Rutele de citire (`GET /clipuri/{job}`, `/output/...`) și celelalte rute rămân fără cheie. | **Obligatoriu:** trimite header-ul `X-API-Key` la `POST /genereaza`, din codul Laravel de pe server (nu din JavaScript-ul paginii, ca cheia să nu ajungă în browser). |
| 12.12 (v5.8) | `GET /clipuri/{job}`, răspuns: `video_url`, `imagini_url` | **Câmpuri noi:** URL-urile complete ale clipului și ale imaginilor (ex. `http://172.20.10.8:8000/output/j_cd34/clip.mp4`), construite din `PUBLIC_BASE_URL` al serverului sau, dacă lipsește, din adresa cererii. `video` și `imagini` rămân relative, neschimbate; `video_url` e `null` cât timp `video` e `null`. | Nimic obligatoriu; le poate pune direct în `<video src>` și `<img src>`, ca să le redea de pe alt laptop. |
| 12.12 (v5.8) | CORS | **Configurabil:** `CORS_ORIGINS` din `.env`-ul serverului (adresele site-ului, separate prin virgulă). Gol = orice adresă, ca până acum. | Nimic; colegul spune adresa site-ului, ca să fie pusă în `CORS_ORIGINS`. |
| 13.12 (v5.9) | `POST /potrivire-talente`, `recomandari[].scor` | **Fără câmp nou; regulă nouă de calcul:** `scor` e **scorul final, după plafonul de nișă**. Dacă talentul nu are **nicio temă de domeniu** a brandului (`profil_brand.teme_domeniu`, vezi mai jos; fără categoriile generice TikTok, Content Creators, Vloggers, Celebrities, clipuri_scurte, vlog, tv) în categoriile sau în tipul lui de conținut, `scor` e cel mult 44, ca bugetul, valorile și temele secundare (ex. lifestyle) să nu ducă singure un talent pe primul loc. Dacă profilul nu are `teme_domeniu` (profil vechi din cache sau de rezervă), temele de domeniu sunt primele două categorii tematice din `categorii_relevante`. Ordinea recomandărilor rămâne după `scor`; între talentele plafonate decide scorul dinainte de plafon. `scor_detaliat` și componenta `nisa` nu se schimbă. | Nimic. |
| 13.12 (v5.9) | `POST /potrivire-talente`, răspuns: `recomandari[].calitate_potrivire`, `recomandari[].motiv_calitate` | **Câmpuri noi, mereu prezente:** `calitate_potrivire` = `buna` (`scor` ≥ 60), `partiala` (45–59) sau `slaba` (≤ 44), după `scor` (cel final); `motiv_calitate` = o frază calculată în cod, de exemplu „Nișă îndepărtată: nicio temă de domeniu a brandului (gătit, recenzii de mâncare) nu apare în conținutul talentului (are în comun doar: lifestyle); scorul final e limitat la cel mult 44.” (temele apar cu denumiri pentru oameni, în română, fără dubluri) sau „Potrivire parțială (scor 59): puține valori comune.” `motiv` (textul AI) nu se schimbă. | Nimic obligatoriu; poate afișa o etichetă (bună / parțială / slabă) și fraza sub scor. |
| 13.12 (v5.9) | `POST /potrivire-talente`, răspuns: `nota_catalog` | **Câmp nou:** când nicio recomandare nu e `buna`, textul „Catalogul demo nu are încă un talent foarte potrivit pentru acest brand.”; altfel `null`. Recomandările rămân, ca alternative, cu `motiv` și `motiv_calitate`. | Nimic obligatoriu; când nu e `null`, o poate arăta deasupra recomandărilor. |
| 13.12 (v5.9) | `POST /potrivire-talente`, `recomandari[].motiv` | **Fără câmp nou; text mai cinstit:** la `calitate_potrivire` `partiala` sau `slaba`, `motiv` (scris de AI) spune din prima propoziție de ce potrivirea e limitată și apoi de ce merită totuși luat în calcul talentul (de exemplu reach sau CPM bun). La `buna` rămâne ca înainte. Temele și valorile apar cu cuvinte obișnuite, nu cu coduri. | Nimic. |
| 13.12 (v5.9) | `POST /profil-brand`, `profil_brand.categorii_relevante` | **Fără câmpuri schimbate:** promptul cere întâi categoriile tematice GTU ale domeniului (ex. Cooking pentru mâncare și cafenele, Sport pentru fitness și energizante, Beauty & Fashion pentru cosmetice, Travel pentru turism și mobilitate) și evită genericele. Profilurile deja în cache rămân până la `reimprospateaza: true`. | Nimic. |
| 13.12 (v5.9) | `POST /profil-brand`, `POST /potrivire-talente`, răspuns: `profil_brand.teme_domeniu` | **Câmp nou, opțional:** 1–2 categorii tematice care descriu domeniul produsului (ex. `["Cooking", "food_review"]` pentru o cafenea), alese explicit de AI din aceeași listă ca `categorii_relevante`. Pe ele se aplică plafonul de nișă. Poate lipsi sau fi `[]` la profilurile vechi din cache și la cel de rezervă (`generat_de: "fallback"`). | Nimic obligatoriu; le poate afișa ca „domeniul brandului”. |

**v5.1–v5.5 sunt doar adăugiri:** rutele 1–4 și câmpurile lor nu s-au schimbat; nici câmpurile adăugate în v5.1–v5.3.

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
- `401` *(v5.8)*: cheie de acces lipsă sau greșită la `POST /genereaza` (header-ul `X-API-Key`).
- `404`: piesă, idee sau job inexistent.
- `422`: câmp lipsă sau valoare nepermisă (de exemplu `durata: 30` sau `format: "vlog"`).
- `500`: eroare internă.
- `501`: etapă încă neimplementată (`/genereaza` cu `etapa: "film"`).
- `502`: generarea ideilor cu Claude a eșuat. Se poate reîncerca.
- `503` *(v5.8)*: serverul nu are cheia de acces configurată (`HOOK_API_KEY`); `POST /genereaza` e închisă.

## Fluxul *(parcată, nefolosită în demo)*
1. `POST /piesa`: încarci mp3-ul, versurile și, opțional, titlul. Primești `piesa_id`.
2. `POST /idei`: trimiți `piesa_id`, `durata`, `format` și, opțional, `brand`. Primești fragmentul ales și 3 idei.
3. `POST /genereaza` cu `etapa: "storyboard"`: o imagine pe plan, plus un clip de previzualizare. Arăți imaginile pentru aprobare.
4. `POST /genereaza` cu `etapa: "film"` *(urmează)*: fiecare plan devine un video de ~5 s, cu imaginea din storyboard ca prim cadru. Montajul taie din ele pe beat. Rezultatul e clipul final.
5. `GET /clipuri/{job}`: întrebi la fiecare 2–3 secunde până când `stare` e `gata` sau `eroare`.

---

## 1. `POST /piesa`: încarcă piesa *(parcată, nefolosită în demo)*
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

## 2. `POST /idei`: alege fragmentul și propune 3 idei de poveste *(parcată, nefolosită în demo)*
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

## 3. `POST /genereaza`: pornește o etapă de generare *(parcată, nefolosită în demo)*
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

## 4. `GET /clipuri/{job}`: starea și rezultatul *(parcată, nefolosită în demo)*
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

## 5. Potrivire brand ↔ talente GTU (v5.1, doar adăugiri)
Un brand dă produsul, bugetul, publicul țintă și, opțional, site-ul. Serverul face profilul brandului (AI),
calculează un scor transparent pentru fiecare talent din catalog (cod, fără AI) și recomandă 2–3 talente,
fiecare cu motivul și un concept de campanie (AI). Nu folosește piese, nu face clipuri și nu consumă credite Magnific.

Reguli pentru afișare:
- Valorile și publicul talentelor sunt **estimări** (`estimat: true`). Interfața le prezintă ca atare.
- Prețurile sunt **estimări de piață pe nivel, nu tarife GTU**. `plaja_pret.eticheta` se afișează lângă preț.
- `null` înseamnă **necunoscut**, nu zero sau fals.

### 5.1 `GET /talente`: catalogul
**Răspuns `200`:**
```json
{
  "talente": [
    {
      "id": "killa-fonic",
      "nume": "Killa Fonic",
      "tip": "artist",
      "nivel": "mid",
      "platforma_principala": { "platforma": "youtube", "urmaritori": 356000, "sursa": "GTU" },
      "valori": [ { "valoare": "autenticitate", "estimat": true }, { "valoare": "creativitate", "estimat": true } ],
      "categorii": ["Artists"],
      "tip_continut": ["videoclipuri_muzicale", "concerte", "clipuri_scurte"]
    }
  ]
}
```
- `nivel`: `micro | mid | macro | mega`, după cea mai mare platformă.
- `platforma_principala.sursa`: `live 2026-12-12` (citit azi) sau `GTU` (din pagina GTU, posibil vechi).

### 5.2 `POST /potrivire-talente`: profilul brandului și talentele recomandate
**Cerere:**
```json
{
  "nume": "VoltUp",
  "site": "https://voltup.example",
  "produs": "băutură energizantă pentru tineri",
  "buget_eur": 3000,
  "public_tinta": { "varsta_min": 18, "varsta_max": 25, "descriere": "studenți, gaming și sport" },
  "platforme_dorite": ["tiktok", "instagram"],
  "valori_confirmate": null,
  "limita": 3
}
```

| Câmp | Obligatoriu | Descriere |
|---|---|---|
| `nume` | da | numele brandului |
| `produs` | da | ce vinde brandul, o frază |
| `site` | nu | site-ul brandului; dacă nu se poate citi, potrivirea merge mai departe fără el (`profil_brand.site_citit: false`) |
| `buget_eur` | nu | bugetul brandului, în EUR, comparat cu plaja de preț pe livrabil a nivelului; fără el, componenta `buget` e neutră |
| `public_tinta` | nu | `varsta_min`, `varsta_max` (13–99), `descriere` opțională; fără el, componenta `public` e neutră |
| `platforme_dorite` | nu | din `instagram`, `tiktok`, `facebook`, `youtube`; fără ele, componenta `platforme` e neutră |
| `valori_confirmate` | nu | cel mult 3 valori din vocabularul catalogului; înlocuiesc valorile propuse de AI (pas de confirmare opțional) |
| `poza_url` | nu | acceptată, ca la `/idei`, dar nefolosită |
| `limita` | nu | câte talente recomandate, 1–5 (implicit 3) |
| `nr_livrabile` *(v5.2)* | nu | câte livrabile intră în estimarea de reach, 1–50 (implicit 3) |
| `ordonare` *(v5.2)* | nu | `potrivire` (implicit, după scor) sau `rentabilitate` (CPM crescător, `null` la final); aceleași talente, altă ordine |
| `reimprospateaza` *(v5.4)* | nu | `true` = profilul brandului și *(v5.5)* motivele și conceptele se cer din nou AI-ului, nu din cache (implicit `false`) |

**Răspuns `200`** (prescurtat: o singură recomandare):
```json
{
  "profil_brand": {
    "valori": ["autenticitate", "distractie", "creativitate"],
    "ton": ["energic", "amuzant"],
    "interese_public": ["hip-hop", "trenduri TikTok"],
    "categorii_relevante": ["clipuri_scurte", "videoclipuri_muzicale"],
    "categorie_produs": "bauturi_energizante",
    "teme_evitate": [],
    "rezumat": "Băutură energizantă pentru tineri activi.",
    "generat_de": "claude",
    "site_citit": true
  },
  "recomandari": [
    {
      "talent_id": "killa-fonic",
      "nume": "Killa Fonic",
      "nivel": "mid",
      "scor": 89,
      "scor_detaliat": { "valori": 0.75, "public": 0.73, "nisa": 1.0, "buget": 1.0, "platforme": 1.0, "modificator_atentie": 5.0 },
      "componente_neutre": [],
      "valori_comune": [ { "valoare": "autenticitate", "estimat": true }, { "valoare": "creativitate", "estimat": true } ],
      "public": { "talent": "18-24", "brand": "18-25", "estimat": true },
      "motiv": "Valori comune: autenticitate și creativitate. Publicul estimat 18–24 se suprapune aproape complet cu ținta 18–25 a brandului.",
      "concept_campanie": {
        "idee": "O sesiune de studio până noaptea târziu, cu VoltUp pe consolă, în stilul clipurilor lui scurte.",
        "format": "Reel de 30 s, behind the scenes",
        "platforma": "instagram",
        "livrabile": ["1 Reel", "3 Stories"]
      },
      "plaja_pret": {
        "min": 800, "max": 3000, "moneda": "EUR", "premium_la_cerere": false,
        "afisare": "800–3.000 EUR",
        "eticheta": "Estimare orientativă de piață pe nivel, nu tarif GTU."
      },
      "in_buget": true,
      "riscuri": [
        { "tip": "atentie_brand", "mesaj": "Versuri urbane: verificați potrivirea cu brandurile de familie sau pentru copii.", "brand_existent": null, "categorie": null },
        { "tip": "date_vechi", "mesaj": "Cifrele platformei principale (youtube) vin din pagina GTU și pot fi vechi.", "brand_existent": null, "categorie": null }
      ],
      "reach": {
        "platforma": "tiktok", "vizualizari_mediane": 214000, "nr_livrabile": 3, "vizualizari_estimate": 642000,
        "cost_estimat_eur": 5700, "cpm_estimat_eur": 9, "estimat": true, "nota": null
      }
    }
  ],
  "excluse": [],
  "generat_de": "claude",
  "durata_ms": 31500
}
```
Câmpuri:
- `scor`: 0–100, ordinea recomandărilor. *(v5.9)* E **scorul final, după plafonul de nișă** (vezi mai jos). Se calculează în cod, din 5 componente (fiecare 0–1) și un modificator:
  - `valori` 35%: valorile comune (ordinea brandului contează) și tonul comun;
  - `public` 25%: suprapunerea vârstelor și interesele comune;
  - `nisa` 15%: categoriile și tipul de conținut;
  - `buget` 15%: bugetul față de plaja nivelului (la `mega`: 0,5 de la 8.000 € în sus, altfel 0,1);
  - `platforme` 10%: platformele dorite pe care talentul are cel puțin 10.000 de urmăritori;
  - `modificator_atentie`: puncte în plus sau în minus (cel mult ±5) din vizualizările TikTok raportate la urmăritori; `0` dacă nu se știu.
- `componente_neutre`: componentele fără date suficiente, tratate neutru (0,5). Interfața poate afișa „date insuficiente, tratat neutru”.
- `plaja_pret`: `min` și `max` sunt `null` la `mega`, cu `premium_la_cerere: true` și `afisare: "Premium, la cerere"`.
- `in_buget`: bugetul acoperă minimul plajei nivelului (`mega` niciodată); `null` dacă brandul nu a dat buget. Dacă au dat buget, între recomandări e mereu cel puțin un talent în buget.
- `riscuri[].tip`: `conflict_categorie` (talentul are deja un brand vizibil din aceeași categorie, cu `brand_existent` și `categorie`; de verificat cu agenția), `atentie_brand`, `date_vechi`, `public_necunoscut`. Riscurile nu schimbă scorul.
- `excluse`: talentele scoase înainte de scor, ca `{ "talent_id", "nume", "motiv" }`, de exemplu `{ "talent_id": "selly", "nume": "Selly", "motiv": "Categoria „alcool” e restricționată, iar publicul talentului poate include minori." }`. Motivele: categorie restricționată (alcool, pariuri, tutun sau băuturi energizante) cu public care poate include minori, ori o temă evitată de brand care apare în tipul de conținut sau în subiectul unei atenționări (textul dinaintea „:”). La băuturi energizante, motivul e „Public estimat cu minori; vânzarea către minori e interzisă (Legea 42/2024)”.
- *(v5.9)* **Plafonul de nișă:** dacă talentul nu are nicio temă de domeniu a brandului (`profil_brand.teme_domeniu`, fără TikTok, Content Creators, Vloggers, Celebrities, clipuri_scurte, vlog, tv) în categoriile sau în tipul lui de conținut, `scor` e cel mult 44. Fără `teme_domeniu` în profil, temele de domeniu sunt primele două categorii tematice din `categorii_relevante`; fără nicio temă, plafonul nu se aplică.
- *(v5.9)* `calitate_potrivire`: `buna` (`scor` ≥ 60), `partiala` (45–59), `slaba` (≤ 44); `motiv_calitate`: de ce are eticheta (nișă îndepărtată, teme comune sau componentele slabe).
- *(v5.9)* `nota_catalog`: „Catalogul demo nu are încă un talent foarte potrivit pentru acest brand.” când nicio recomandare nu e `buna`; altfel `null`.
- `generat_de`: `claude` sau `fallback`. Dacă AI-ul nu răspunde, răspunsul vine **tot cu `200`**: profil de rezervă (`categorie_produs: "altele"`) și motive scrise din șablon. `profil_brand.generat_de` spune separat cum s-a făcut profilul.
- Erori: `422` pentru câmpuri lipsă sau nepermise (de exemplu `limita: 6`, o platformă necunoscută sau o valoare din afara vocabularului).

### 5.3 Reach și cost pe 1.000 de vizualizări (v5.2, adăugire la `POST /potrivire-talente`)
Fiecare recomandare primește `reach`, calculat în cod (fără AI). **Nu intră în scor.**
- `vizualizari_estimate` = vizualizările mediane TikTok × `nr_livrabile`.
- `cost_estimat_eur` = mijlocul plajei de preț a nivelului (EUR pe livrabil) × `nr_livrabile`.
- `cpm_estimat_eur` = cost estimat / vizualizări estimate × 1.000, rotunjit (deci nu depinde de `nr_livrabile`).
- Toate sunt estimări (`estimat: true`), din aceleași plaje orientative de preț.

Cazuri speciale, cu `nota`:
- fără vizualizări mediane: toate cifrele sunt `null` (nu `0`), `nota: "date insuficiente"`;
- la `mega`: `cost_estimat_eur` și `cpm_estimat_eur` sunt `null`, vizualizările se afișează, `nota: "Premium, la cerere"`;
- dacă `tiktok` nu e în `platforme_dorite` (sau acestea lipsesc), nota conține „estimare pe TikTok”;
- notele se pot combina, separate de „; ”. `nota: null` înseamnă că nu e nimic special;
- *(v5.4)* `afisare_principala`: `false` dacă brandul a trimis `platforme_dorite` și TikTok nu e printre ele. Atunci interfața arată reach-ul doar ca notă gri; cifrele și ordonarea după rentabilitate rămân la fel. `true` în rest (inclusiv când brandul n-a ales platforme).

```json
"reach": { "platforma": "tiktok", "vizualizari_mediane": 120000, "nr_livrabile": 3, "vizualizari_estimate": 360000,
           "cost_estimat_eur": null, "cpm_estimat_eur": null, "estimat": true, "nota": "Premium, la cerere",
           "afisare_principala": true }
```
```json
"reach": { "platforma": "tiktok", "vizualizari_mediane": null, "nr_livrabile": 3, "vizualizari_estimate": null,
           "cost_estimat_eur": null, "cpm_estimat_eur": null, "estimat": true, "nota": "date insuficiente; estimare pe TikTok",
           "afisare_principala": false }
```
Cu `"ordonare": "rentabilitate"`, recomandările (aceleași talente ca la `potrivire`) vin în ordinea CPM-ului crescător; cele cu `cpm_estimat_eur: null` sunt la final.

### 5.4 `POST /profil-brand`: doar profilul brandului (v5.2)
Pentru ecranul în care brandul își confirmă valorile, înainte de potrivire.

**Cerere:** aceleași câmpuri ca la `POST /potrivire-talente`, fără `limita`, `nr_livrabile` și `ordonare` (altfel `422`); `reimprospateaza` *(v5.4)* e acceptat:
```json
{
  "nume": "VoltUp",
  "produs": "băutură energizantă pentru tineri",
  "buget_eur": 3000,
  "public_tinta": { "varsta_min": 18, "varsta_max": 25 },
  "platforme_dorite": ["tiktok", "instagram"]
}
```
**Răspuns `200`:** exact obiectul `profil_brand` de la `/potrivire-talente`:
```json
{
  "valori": ["ambitie_succes", "distractie", "comunitate"],
  "ton": ["energic", "amuzant"],
  "interese_public": ["trenduri TikTok", "gaming"],
  "categorii_relevante": ["clipuri_scurte", "entertainment"],
  "categorie_produs": "bauturi_energizante",
  "teme_evitate": ["Alcool"],
  "rezumat": "Băutură energizantă pentru tineri activi.",
  "generat_de": "claude",
  "site_citit": false
}
```
- Profilul rămâne în cache pe server, după `nume`, `site`, `produs` și `public_tinta`; din v5.4, cache-ul e persistent (și după repornire), iar `reimprospateaza: true` îl ocolește. Un apel următor la `/potrivire-talente` cu aceleași date nu îl mai cere AI-ului, deci e mai rapid.
- Flux recomandat: `/profil-brand` → brandul confirmă sau schimbă valorile (cel mult 3, din vocabular) → `/potrivire-talente` cu `valori_confirmate`.
- Durează ~5 s. Dacă AI-ul nu răspunde: tot `200`, cu `generat_de: "fallback"`.

### 5.5 `GET /vocabular`: valorile, tonurile și categoriile permise (v5.3)
**Răspuns `200`:**
```json
{
  "valori": ["autenticitate", "umor", "familie", "aventura_calatorie", "…"],
  "tonuri": ["amuzant", "inspirational", "educativ", "premium", "relaxat", "energic", "emotional"],
  "categorii_brand": ["alimente_bauturi", "bauturi_energizante", "alcool", "…", "altele"]
}
```
- 18 valori, 7 tonuri, 23 de categorii, exact cele din catalog. `valori_confirmate` acceptă doar valori din `valori`.

---

## 6. Panoul agenției GTU (v5.3, doar adăugiri)
Brandul trimite o cerere pentru un talent recomandat; agenția o vede în panou, o discută, o aprobă cu prețul final
sau o respinge. Statisticile arată pipeline-ul și cât de bine se potrivesc estimările de preț cu tarifele reale.

GDPR: în afară de datele brandului și ale talentului se salvează doar `contact_email`, opțional. Emailul nu apare în loguri.
Datele demo sunt fictive (branduri inventate, emailuri pe domenii `.example`); serverul le pune la loc cu
`python -m app.unelte.reseteaza_cereri`.

### Cererea (obiectul întors de toate rutele)
```json
{
  "id": "c_demo0003",
  "creat_la": "2026-12-12T11:05:00Z",
  "brand": {
    "nume": "Cont Zero", "site": null, "produs": "aplicație de bugetare și cont bancar pentru studenți",
    "buget_eur": 1500.0, "public_tinta": { "varsta_min": 18, "varsta_max": 26, "descriere": null },
    "platforme_dorite": ["tiktok", "instagram"], "valori_confirmate": null, "poza_url": null,
    "contact_email": null
  },
  "talent_id": "profa-de-social-media",
  "talent_nume": "Profa de Social Media",
  "recomandare": {
    "scor": 72,
    "concept_campanie": { "idee": "…", "format": "Reel educativ de 45 s, tutorial în 3 pași", "platforma": "instagram", "livrabile": ["1 Reel", "3 Stories", "1 clip TikTok adaptat"] },
    "reach": { "platforma": "tiktok", "vizualizari_mediane": 1000, "nr_livrabile": 3, "vizualizari_estimate": 3000, "cost_estimat_eur": 1425, "cpm_estimat_eur": 475, "estimat": true, "nota": null },
    "plaja_pret": { "min": 150, "max": 800, "moneda": "EUR", "premium_la_cerere": false, "afisare": "150–800 EUR", "eticheta": "Estimare orientativă de piață pe nivel, nu tarif GTU." },
    "riscuri": [],
    "rezumat_profil": "Cont Zero este o aplicație de bugetare și un cont bancar dedicate studenților…"
  },
  "status": "aprobata",
  "pret_final_eur": 600.0,
  "talent_alternativ_id": null,
  "talent_alternativ_nume": null,
  "nota_agentie": "Aprobat: 1 TikTok, 1 Reel, 3 Stories.",
  "istoric": [
    { "status": "noua", "ora": "2026-12-12T11:05:00Z" },
    { "status": "in_discutie", "ora": "2026-12-12T11:30:00Z" },
    { "status": "aprobata", "ora": "2026-12-12T12:10:00Z" }
  ]
}
```
- `status`: `noua | in_discutie | aprobata | respinsa`. Orele sunt ISO 8601, în UTC.
- `recomandare`: copia recomandării din momentul trimiterii (nu se recalculează), plus `rezumat_profil`; `null` dacă brandul n-a trimis recomandarea.
- `pret_final_eur`: prețul final **pe livrabil**, în EUR (aceeași unitate ca `plaja_pret`), completat de agenție.
- `talent_alternativ_id` / `talent_alternativ_nume`: talentul propus de agenție în locul celui cerut.

### 6.1 `POST /cereri`: brandul trimite o cerere
**Cerere:**
```json
{
  "brand": { "nume": "VoltUp", "produs": "băutură energizantă pentru tineri", "buget_eur": 3000,
             "public_tinta": { "varsta_min": 18, "varsta_max": 25 }, "platforme_dorite": ["tiktok", "instagram"],
             "contact_email": "parteneriate@voltup.example" },
  "talent_id": "killa-fonic",
  "recomandare": { "…": "recomandarea întreagă, exact cum a venit în /potrivire-talente → recomandari[]" },
  "rezumat_profil": "…profil_brand.rezumat de la /potrivire-talente"
}
```
- `brand`: aceleași câmpuri ca la `/potrivire-talente` (fără `limita`, `nr_livrabile`, `ordonare`), plus `contact_email` opțional.
- `recomandare` și `rezumat_profil` sunt opționale; dacă vine `recomandare`, trebuie să fie pentru același `talent_id`.
- **Răspuns `201`:** cererea creată, cu `status: "noua"` și o intrare în `istoric`.
- `422`: talent inexistent în catalog, recomandare pentru alt talent, email invalid, câmp necunoscut.

### 6.2 `GET /cereri?status=`: lista
- **Răspuns `200`:** `{ "cereri": [ …cereri… ] }`, cea mai nouă prima.
- `status` e opțional (`noua | in_discutie | aprobata | respinsa`); altă valoare dă `422`.

### 6.3 `GET /cereri/{id}`: detaliul
- **Răspuns `200`:** cererea. `404` dacă nu există.

### 6.4 `PATCH /cereri/{id}`: agenția schimbă statusul
**Cerere** (toate câmpurile opționale; cele lipsă rămân neschimbate):
```json
{ "status": "aprobata", "pret_final_eur": 600, "talent_alternativ_id": null, "nota_agentie": "Aprobat: 1 TikTok, 1 Reel, 3 Stories." }
```
Tranziții permise:

| Din | În |
|---|---|
| `noua` | `in_discutie`, `aprobata`, `respinsa` |
| `in_discutie` | `aprobata`, `respinsa` |
| `aprobata`, `respinsa` | nimic: cererea nu se mai schimbă deloc (nici nota) |

- Fiecare schimbare de status adaugă `{ "status", "ora" }` în `istoric`. Fără `status`, se schimbă doar celelalte câmpuri.
- `aprobata` cere `pret_final_eur` (în același PATCH sau dat înainte).
- **Răspuns `200`:** cererea actualizată.
- `404`: cererea nu există. **`409`:** tranziție nepermisă sau cerere deja aprobată/respinsă (nu se scrie nimic).
  `422`: aprobare fără preț, talent alternativ inexistent sau identic cu cel cerut.

### 6.5 `GET /cereri/statistici`
**Răspuns `200`** (pe datele demo):
```json
{
  "cereri_noi": 1,
  "valoare_pipeline_eur": 8000.0,
  "cereri_pipeline_fara_buget": 0,
  "top_talente_cerute": [
    { "talent_id": "alina-sorescu", "nume": "Alina Sorescu", "cereri": 1 },
    { "talent_id": "killa-fonic", "nume": "Killa Fonic", "cereri": 1 },
    { "talent_id": "profa-de-social-media", "nume": "Profa de Social Media", "cereri": 1 }
  ],
  "pret_real_vs_estimat": [
    { "nivel": "micro", "cereri_aprobate": 1, "media_pret_aprobat_eur": 600.0, "mijloc_plaja_estimata_eur": 475.0, "raport_real_estimat": 1.26 },
    { "nivel": "mid", "cereri_aprobate": 0, "media_pret_aprobat_eur": null, "mijloc_plaja_estimata_eur": 1900.0, "raport_real_estimat": null },
    { "nivel": "macro", "cereri_aprobate": 0, "media_pret_aprobat_eur": null, "mijloc_plaja_estimata_eur": 5500.0, "raport_real_estimat": null },
    { "nivel": "mega", "cereri_aprobate": 0, "media_pret_aprobat_eur": null, "mijloc_plaja_estimata_eur": null, "raport_real_estimat": null }
  ]
}
```
- `valoare_pipeline_eur`: suma bugetelor cererilor `noua` și `in_discutie`; cele fără buget nu se adună, se numără în `cereri_pipeline_fara_buget`.
- `top_talente_cerute`: primele 3 talente după numărul de cereri (talentul cerut de brand).
- `pret_real_vs_estimat`: pe fiecare nivel, media `pret_final_eur` a cererilor aprobate față de mijlocul plajei estimate.
  Nivelul e al talentului care face campania (alternativa, dacă există). `raport_real_estimat` > 1 înseamnă tarife reale
  peste estimare. La `mega` nu există plajă, deci mijlocul și raportul sunt `null`.

---

## Istoric
- **v5.9:** `/potrivire-talente`: `scor` e scorul final, după plafonul de nișă (nicio temă de domeniu comună → cel mult 44); câmp nou `profil_brand.teme_domeniu`; câmpuri noi `recomandari[].calitate_potrivire`, `recomandari[].motiv_calitate` și `nota_catalog`; promptul profilului cere categoriile tematice GTU; la potrivirile parțiale și slabe, `motiv` spune cinstit limita și de ce merită totuși talentul. Câmpurile existente nu s-au redenumit și nu s-au șters.
- **v5.8:** `POST /genereaza` cere header-ul `X-API-Key` (`401` fără cheie, `503` dacă serverul nu are cheie); `GET /clipuri/{job}` întoarce în plus `video_url` și `imagini_url` (URL-uri complete); CORS configurabil (`CORS_ORIGINS`). Câmpurile existente nu s-au schimbat.
- **v5.5:** cache persistent și pentru motive și concepte; `reimprospateaza: true` îl ocolește. Fără câmpuri noi; nimic existent nu s-a schimbat.
- **v5.4:** `reimprospateaza` la `/profil-brand` și `/potrivire-talente` (cache de profiluri persistent); `reach.afisare_principala`; partea video marcată „parcată, nefolosită în demo”. Doar adăugiri: nimic existent nu s-a schimbat.
- **v5.3:** rute noi `GET /vocabular` și panoul agenției (`POST /cereri`, `GET /cereri`, `GET /cereri/{id}`, `PATCH /cereri/{id}`, `GET /cereri/statistici`), cu codul `409`. Doar adăugiri: nimic existent nu s-a schimbat.
- **v5.2:** `/potrivire-talente` primește `nr_livrabile` și `ordonare` și întoarce `recomandari[].reach` (opționale); rută nouă `POST /profil-brand`; excluderea citește doar subiectul atenționărilor, iar băuturile energizante sunt categorie restricționată. Doar adăugiri: nimic existent nu s-a schimbat.
- **v5.1:** rute noi `GET /talente` și `POST /potrivire-talente` (potrivirea brand ↔ talente GTU). Doar adăugiri: nimic existent nu s-a schimbat.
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
