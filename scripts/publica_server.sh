#!/usr/bin/env bash
# Publică Hook Factory pe serverul de potrivire a talentelor și repornește serviciul.
# Se rulează de pe Mac, din orice folder:
#   scripts/publica_server.sh          urcă proiectul, instalează pachetele noi, repornește serviciul
#   scripts/publica_server.sh --test   doar arată ce s-ar urca (rsync --dry-run); pe server nu se schimbă nimic
# Se oprește la prima eroare. .env-ul de pe server (cu ANTHROPIC_API_KEY) nu se atinge.
set -euo pipefail

SERVER="hf-collab@46.62.235.248"
DESTINATIE="/opt/hook-factory-matching/"
# Doar ce e nou pentru potrivire; restul bibliotecilor sunt deja pe server și nu le atingem.
PACHETE_NOI="anthropic==2.20.0"
RADACINA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Nu pleacă niciodată pe server: secretele, mediul local, git, clipurile, piesele, pozele personajului,
# notele locale și datele de lucru ale panoului (serverul le are pe ale lui).
EXCLUSE=(
    ".env"
    ".venv/"
    ".git/"
    "__pycache__/"
    "output/"
    "piese/"
    "poze_personaj/"
    "Poze Personaj/"
    "Brand Maching/"
    "predare-cont-nou-hackstage.md"
    "data/cereri.json"
    "data/*.lock"
    "data/cache_*.json"
    ".pytest_cache/"
    ".ruff_cache/"
    ".vscode/"
    ".DS_Store"
)

mod_test=false
case "${1:-}" in
    "") ;;
    --test) mod_test=true ;;
    *) echo "Folosire: $0 [--test]" >&2; exit 2 ;;
esac

# --omit-dir-times: pe server, folderele nu sunt ale noastre, deci nu le putem schimba timpii (altfel rsync iese cu 23)
optiuni=(-rlt --omit-dir-times --no-perms --no-owner --no-group --compress --itemize-changes)
for model in "${EXCLUSE[@]}"; do
    optiuni+=(--exclude "$model")
done

if $mod_test; then
    echo "== Test: ce s-ar urca pe $SERVER:$DESTINATIE (pe server nu se schimbă nimic)"
    rsync "${optiuni[@]}" --dry-run "$RADACINA/" "$SERVER:$DESTINATIE"
    exit 0
fi

echo "== 1/3 Urc proiectul pe $SERVER:$DESTINATIE"
rsync "${optiuni[@]}" "$RADACINA/" "$SERVER:$DESTINATIE"

echo "== 2/3 Instalez pe server: $PACHETE_NOI"
ssh "$SERVER" "cd '$DESTINATIE' && .venv/bin/pip install $PACHETE_NOI"

echo "== 3/3 Repornesc serviciul"
ssh "$SERVER" /commands/restart-hook-matching

echo "== Gata."
