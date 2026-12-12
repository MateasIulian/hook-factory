# CONTRACT.md: interfață ↔ server (v3)

Sursa de adevăr pentru rute și formate. Orice schimbare se discută și se face întâi aici.
Până e gata serverul, interfața folosește exemplele de mai jos ca date false.

## Reguli generale
- Server: `http://localhost:8000`. CORS e deschis pentru interfață.
- Format: JSON, cu excepția `POST /piesa`, care e `multipart/form-data`.
- Timpii sunt în **secunde** (număr zecimal).
- Valori permise pentru `durata`: **`20 | 40 | 60`**.
- Valori permise pentru `stil`: **`cinematic | ugc`**.
- ID-urile sunt texte cu prefix: piese `p_…`, idei `i_…`, joburi `j_…`.
- Clipurile se descarcă de la URL-ul relativ din `video`, de exemplu `http://localhost:8000/output/j_cd34.mp4`.

### Erori (la toate rutele)
Cod HTTP 4xx/5xx, cu corpul:
```json
{ "detail": "Fișierul trebuie să fie mp3." }
```
- `400`: date greșite (de exemplu un fișier care nu e mp3 sau versuri goale).
- `404`: piesă, idee sau job inexistent.
- `422`: câmp lipsă sau valoare nepermisă (de exemplu `durata: 30`).
- `500`: eroare internă.
- `502`: generarea ideilor cu Claude a eșuat. Se poate reîncerca.

## Fluxul
1. `POST /piesa`: încarci mp3-ul și versurile și primești `piesa_id`.
2. `POST /idei`: trimiți `piesa_id`, `durata`, `stil` și, opțional, `brand`. Primești fragmentul ales și 3 idei.
3. `POST /genereaza`: trimiți **o** idee aleasă și primești un `job`. Un job face un clip.
4. `GET /clipuri/{job}`: întrebi la fiecare 2–3 secunde până când `stare` e `gata` sau `eroare`.

---

## 1. `POST /piesa`: încarcă piesa
Salvează mp3-ul și versurile și analizează audio (tempo, beat-uri), ca `/idei` să fie rapid.

**Cerere:** `multipart/form-data`

| Câmp | Tip | Obligatoriu | Descriere |
|---|---|---|---|
| `fisier` | fișier mp3 | da | piesa |
| `versuri` | text | da | versurile, lipite ca text |

Exemplu cu curl:
```bash
curl -X POST http://localhost:8000/piesa \
  -F "fisier=@piesa.mp3" \
  -F "versuri=Strofa 1...
Refren..."
```

**Răspuns `200`:**
```json
{
  "piesa_id": "p_ab12",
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
  "durata": 40,
  "stil": "cinematic",
  "brand": {
    "nume": "Fresh Cola",
    "descriere": "răcoritoare la doză, pentru vară și ieșiri cu prietenii",
    "poza_url": null
  }
}
```
- `stil`:
  - `cinematic`: mini-film cu personaj, poveste început → tensiune → eliberare pe refren, cadre de 4–5 s, text minim pe ecran;
  - `ugc`: pare filmat cu telefonul, o situație în care se regăsește oricine, text POV pe ecran, cadre de 1–3 s.
- `brand` e opțional: lipsește sau e `null` pentru clipul fără brand.
- `brand.nume` e obligatoriu când există brand; `brand.descriere` e o frază scurtă despre produs.
- `brand.poza_url` e opțional și **încă nefolosit**. E rezervat pentru mai târziu.

**Răspuns `200`:**
```json
{
  "piesa_id": "p_ab12",
  "durata": 40,
  "stil": "cinematic",
  "fragment": {
    "start": 45.2,
    "final": 85.2,
    "motiv": "începe cu ultimul vers dinaintea refrenului și prinde refrenul complet"
  },
  "idei": [
    {
      "idee_id": "i_ef56",
      "titlu": "Mesajul pe care nu l-a trimis",
      "rezumat": "O fată scrie și șterge un mesaj către fostul iubit, apoi îl trimite exact când intră refrenul.",
      "personaj": "Ana, 22 de ani, studentă, părul prins, hanorac gri, cameră cu lumini calde",
      "cadre": [
        { "de_la": 0.0, "pana_la": 4.8, "descriere": "Prim-plan: Ana în pat, se uită la telefon, noaptea." },
        { "de_la": 4.8, "pana_la": 9.7, "descriere": "Degetul ei scrie și șterge un mesaj." },
        { "de_la": 9.7, "pana_la": 20.0, "descriere": "Ana iese pe balcon, privește orașul." },
        { "de_la": 20.0, "pana_la": 40.0, "descriere": "Ana zâmbește și apasă trimite; lumina orașului în fundal." }
      ],
      "text_ecran": [
        { "de_la": 0.0, "pana_la": 4.8, "text": "POV: e 3 dimineața și încă te gândești la el" },
        { "de_la": 20.0, "pana_la": 26.0, "text": "și atunci a început refrenul…" }
      ]
    },
    {
      "idee_id": "i_ef57",
      "titlu": "Ultima vară cu gașca",
      "rezumat": "Trei prieteni își iau rămas-bun de la vară pe o plajă goală.",
      "personaj": "Radu, 24 de ani, tricou alb, bronzat, cu prietenii lui",
      "cadre": [
        { "de_la": 0.0, "pana_la": 10.0, "descriere": "Plajă la apus, trei prieteni râd." },
        { "de_la": 10.0, "pana_la": 40.0, "descriere": "Radu deschide o doză Fresh Cola și o ridică spre apus." }
      ],
      "text_ecran": [
        { "de_la": 0.0, "pana_la": 5.0, "text": "POV: ultima seară înainte să se termine vara" }
      ]
    },
    {
      "idee_id": "i_ef58",
      "titlu": "Drumul spre casă",
      "rezumat": "Un tânăr conduce noaptea spre casă și își amintește momente din relație.",
      "personaj": "Mihai, 27 de ani, geacă de piele, mașină veche",
      "cadre": [
        { "de_la": 0.0, "pana_la": 20.0, "descriere": "Mihai la volan, luminile orașului trec pe geam." },
        { "de_la": 20.0, "pana_la": 40.0, "descriere": "Flash-uri cu o fată care râde, apoi drum gol." }
      ],
      "text_ecran": [
        { "de_la": 0.0, "pana_la": 5.0, "text": "piesa asta când conduci singur noaptea" }
      ]
    }
  ]
}
```
Reguli pentru idei:
- Timpii din `cadre` și `text_ecran` sunt **relativi la începutul clipului** (de la 0 la `durata`).
- Cadrele acoperă tot clipul, fără goluri.
- Personajele sunt **inventate**.
- Cu `brand`, produsul apare natural în 1–2 cadre, nu ca reclamă, fără fața artistului.
- Tăieturile dintre cadre și apariția textelor sunt aliniate de server la beat-urile piesei.
- Răspunsul durează de obicei 20–60 s, deci interfața trebuie să afișeze un indicator de încărcare.

---

## 3. `POST /genereaza`: pornește generarea unui clip
Ideea vine deja legată de piesă, fragment, durată și brand, din `/idei`, așa că ajunge `idee_id`.

**Cerere:**
```json
{ "idee_id": "i_ef56" }
```

**Răspuns `200`:**
```json
{ "job": "j_cd34", "credite_estimate": 325 }
```
- `credite_estimate`: (1 personaj + nr. de cadre) × costul unei imagini (65 de credite, Nano Banana 3).
- **`400`** dacă estimarea depășește limita pe job (implicit 2.500 de credite). Atunci nu pornește nimic.
- `404` dacă ideea nu există.
- Generarea durează câteva minute: interfața întreabă `GET /clipuri/{job}` la fiecare 2–3 s.

---

## 4. `GET /clipuri/{job}`: starea și rezultatul
Exemplu: `GET http://localhost:8000/clipuri/j_cd34`

**Răspuns `200`, în lucru:**
```json
{
  "job": "j_cd34",
  "idee_id": "i_ef56",
  "stare": "in_lucru",
  "progres": 40,
  "etapa": "generez cadrele 2/4",
  "video": null,
  "cost_credite": null,
  "eroare": null
}
```

**Răspuns `200`, gata:**
```json
{
  "job": "j_cd34",
  "idee_id": "i_ef56",
  "stare": "gata",
  "progres": 100,
  "etapa": "gata",
  "video": "/output/j_cd34/clip.mp4",
  "cost_credite": 325,
  "eroare": null
}
```

**Răspuns `200`, eroare:**
```json
{
  "job": "j_cd34",
  "idee_id": "i_ef56",
  "stare": "eroare",
  "progres": 60,
  "etapa": "montaj",
  "video": null,
  "cost_credite": 325,
  "eroare": "FFmpeg a eșuat la montaj."
}
```

Câmpuri:
- `stare`: `in_lucru | gata | eroare`.
- `progres`: 0–100.
- `etapa`: text scurt de afișat în interfață, în ordine:
  - `verific creditele`
  - `generez personajul`
  - `generez cadrele k/N`
  - `montaj`
  - `calculez costul`
  - `gata`
- `cost_credite`: creditele Magnific taxate efectiv. E completat la `gata` și, dacă s-a consumat ceva, și la `eroare`. Dacă nu se poate citi, rămâne `null`.
- `video`: URL relativ, de exemplu `/output/j_cd34/clip.mp4`.

---

## Istoric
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
