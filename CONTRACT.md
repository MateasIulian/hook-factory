# CONTRACT.md: interfață ↔ server (v0, ciornă)

> Prima versiune, de discutat. Până e gata serverul, interfața lucrează cu date false în formatul de mai jos.

- Server: `http://localhost:8000`
- Format: JSON, cu excepția încărcării piesei (multipart).
- `durata`: una dintre valorile `20 | 40 | 60` (secunde).

## 1. `POST /piesa`: încarcă piesa
Cerere (multipart/form-data):
- `fisier`: mp3
- `versuri`: text

Răspuns:
```json
{ "id": "p_ab12", "durata_piesa": 184.5 }
```

## 2. `POST /idei`: propune idei de poveste
Cerere:
```json
{ "piesa_id": "p_ab12", "durata": 40, "brand": null }
```
`brand` e opțional, de exemplu `{ "nume": "..." }`.

Răspuns:
```json
{
  "fragment": { "start": 45.0, "final": 85.0, "motiv": "intră refrenul" },
  "idei": [
    {
      "id": 1,
      "titlu": "...",
      "personaj": "...",
      "cadre": [ { "de_la": 0, "pana_la": 3, "descriere": "..." } ],
      "text_ecran": [ { "la": 0, "text": "POV: ..." } ]
    }
  ]
}
```

## 3. `POST /genereaza`: pornește generarea clipului
Cerere:
```json
{ "piesa_id": "p_ab12", "idee_id": 1, "durata": 40, "brand": null }
```

Răspuns:
```json
{ "job": "j_cd34" }
```

## 4. `GET /clipuri/{job}`: starea și rezultatul
Răspuns:
```json
{
  "job": "j_cd34",
  "stare": "in_lucru",
  "progres": 40,
  "video": null,
  "cost_lei": null,
  "eroare": null
}
```
- `stare`: `in_lucru | gata | eroare`
- Când `stare = gata`, `video` e un URL de descărcare, de exemplu `/output/j_cd34.mp4`.

## De discutat
- Alegerea fragmentului (de 20, 40 sau 60 s) se face la `/piesa` sau la `/idei`?
- Câte idei propunem și câte clipuri se generează pe job?
- Ce conține `brand`: doar numele sau și o imagine?
