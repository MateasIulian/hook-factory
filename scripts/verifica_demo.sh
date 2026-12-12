#!/usr/bin/env bash
# Verifică demo-ul potrivirii brand ↔ talente pe serverul pornit și afișează OK sau EROARE la fiecare pas.
#
#   scripts/verifica_demo.sh
#   BASE_URL=http://localhost:8011 scripts/verifica_demo.sh     # alt port
#
# Pași: resetează cererile demo, apoi GET /talente, POST /profil-brand (VoltUp), POST /potrivire-talente
# (VoltUp, cu profilul din cache), din nou POST /potrivire-talente (totul din cache: același text, în câteva
# secunde) și GET /cereri/statistici. Codul de ieșire e 0 doar dacă toți pașii sunt OK.
# Cere: serverul pornit (uvicorn app.main:app), curl și jq.

set -uo pipefail

RADACINA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASE_URL="${BASE_URL:-http://localhost:8000}"
PYTHON="${PYTHON:-$RADACINA/.venv/bin/python}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
ERORI=0

VOLTUP='{"nume": "VoltUp", "produs": "băutură energizantă pentru tineri", "buget_eur": 3000,
         "public_tinta": {"varsta_min": 18, "varsta_max": 25}, "platforme_dorite": ["tiktok", "instagram"]}'

ok() { printf 'OK      %-22s %s\n' "$1" "$2"; }
eroare() { printf 'EROARE  %-22s %s\n' "$1" "$2"; ERORI=$((ERORI + 1)); }

# cere METODĂ RUTĂ FIȘIER [CORP_JSON] → afișează codul HTTP (000 dacă serverul nu răspunde)
cere() {
    local argumente=(-s -o "$3" -w '%{http_code}' -X "$1" --max-time 150)
    if [ -n "${4:-}" ]; then
        argumente+=(-H 'Content-Type: application/json' --data "$4")
    fi
    curl "${argumente[@]}" "$BASE_URL$2"
}

echo "Verific demo-ul pe $BASE_URL"

# 0. Serverul
if [ "$(cere GET / "$TMP/stare.json")" != "200" ]; then
    eroare "server" "nu răspunde; pornește-l: .venv/bin/uvicorn app.main:app --port 8000"
    exit 1
fi

# 1. Resetarea cererilor demo
if (cd "$RADACINA" && "$PYTHON" -m app.unelte.reseteaza_cereri >"$TMP/reset.log" 2>&1) \
    && [ "$(cere GET /cereri "$TMP/cereri.json")" = "200" ] \
    && [ "$(jq '.cereri | length' "$TMP/cereri.json")" = "3" ]; then
    ok "reset cereri" "3 cereri demo"
else
    eroare "reset cereri" "$(tail -1 "$TMP/reset.log" 2>/dev/null)"
fi

# 2. Catalogul
cod="$(cere GET /talente "$TMP/talente.json")"
if [ "$cod" = "200" ] && [ "$(jq '.talente | length' "$TMP/talente.json")" = "38" ]; then
    ok "GET /talente" "38 de talente"
else
    eroare "GET /talente" "HTTP $cod"
fi

# 3. Profilul brandului (prima dată îl cere lui Claude, apoi rămâne în cache)
cod="$(cere POST /profil-brand "$TMP/profil.json" "$VOLTUP")"
generat="$(jq -r '.generat_de // empty' "$TMP/profil.json" 2>/dev/null)"
if [ "$cod" = "200" ] && [ "$generat" = "claude" ]; then
    ok "POST /profil-brand" "$(jq -r '"\(.categorie_produs), valori: \(.valori | join(", "))"' "$TMP/profil.json")"
else
    eroare "POST /profil-brand" "HTTP $cod, generat_de: ${generat:-?} (fallback = Claude nu răspunde)"
fi

# 4. Potrivirea, cu profilul din cache
start=$(date +%s)
cod="$(cere POST /potrivire-talente "$TMP/potrivire.json" "$VOLTUP")"
secunde=$(( $(date +%s) - start ))
jq -S '.' "$TMP/profil.json" >"$TMP/profil_sortat.json" 2>/dev/null
jq -S '.profil_brand' "$TMP/potrivire.json" >"$TMP/profil_potrivire.json" 2>/dev/null
if [ "$cod" != "200" ]; then
    eroare "POST /potrivire-talente" "HTTP $cod"
elif ! cmp -s "$TMP/profil_sortat.json" "$TMP/profil_potrivire.json"; then
    eroare "POST /potrivire-talente" "profilul nu vine din cache (diferă de /profil-brand)"
elif [ "$(jq -r '.generat_de' "$TMP/potrivire.json")" != "claude" ]; then
    eroare "POST /potrivire-talente" "explicațiile au venit din fallback (Claude nu răspunde)"
else
    ok "POST /potrivire-talente" "$(jq -r '[.recomandari[] | "\(.nume) \(.scor)"] | join(", ")' "$TMP/potrivire.json") (${secunde} s)"
fi

# 4b. Încă o dată: profilul și explicațiile din cache, deci același text, repede
start=$(date +%s)
cod="$(cere POST /potrivire-talente "$TMP/potrivire2.json" "$VOLTUP")"
secunde=$(( $(date +%s) - start ))
jq -S '.recomandari' "$TMP/potrivire.json" >"$TMP/rec1.json" 2>/dev/null
jq -S '.recomandari' "$TMP/potrivire2.json" >"$TMP/rec2.json" 2>/dev/null
if [ "$cod" != "200" ]; then
    eroare "potrivire din cache" "HTTP $cod"
elif ! cmp -s "$TMP/rec1.json" "$TMP/rec2.json"; then
    eroare "potrivire din cache" "textul diferă de prima potrivire"
else
    ok "potrivire din cache" "același text, ${secunde} s"
fi

# 5. Statisticile panoului (valorile datelor demo)
cod="$(cere GET /cereri/statistici "$TMP/statistici.json")"
if [ "$cod" = "200" ] && [ "$(jq '.cereri_noi' "$TMP/statistici.json")" = "1" ] \
    && [ "$(jq '.valoare_pipeline_eur' "$TMP/statistici.json")" = "8000.0" ]; then
    ok "GET /cereri/statistici" "1 cerere nouă, pipeline 8.000 €"
else
    eroare "GET /cereri/statistici" "HTTP $cod, $(jq -c '{cereri_noi, valoare_pipeline_eur}' "$TMP/statistici.json" 2>/dev/null)"
fi

if [ "$ERORI" -eq 0 ]; then
    echo "Demo gata: toți pașii OK."
else
    echo "$ERORI pași cu EROARE."
    exit 1
fi
