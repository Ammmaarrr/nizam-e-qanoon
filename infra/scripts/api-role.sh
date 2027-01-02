#!/usr/bin/env bash
# Give the API's database role (migration 0163, D-428) its login. The password is NIZAM_API_DB_PASSWORD in infra/.env,
# generated on first use; it is passed on stdin, never on a command line and never printed. The role's grants are
# postgres/api-role.sql, made again here because a restored dump carries none. Safe to run again.
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"      # infra/
[ -f .env ] || { echo "api-role: no infra/.env" >&2; exit 1; }
if ! grep -q '^NIZAM_API_DB_PASSWORD=..' .env; then
  pw=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')
  [ -z "$(tail -c1 .env)" ] || echo >> .env
  printf '\n# --- The API logs in to Postgres as nizam_api (D-428), never as the owner ----------\nNIZAM_API_DB_PASSWORD=%s\n' "$pw" >> .env
fi
set -a; . ./.env; set +a
{ cat postgres/api-role.sql
  printf "ALTER ROLE nizam_api LOGIN CONNECTION LIMIT 60 PASSWORD '%s';\n" "$NIZAM_API_DB_PASSWORD"; } \
  | docker compose -f "$(pwd)/compose.yaml" exec -T postgres \
      psql -U "${POSTGRES_USER:-nizam}" -d "${NIZAM_TARGET_DB:-${POSTGRES_DB:-nizam_clean}}" -q -v ON_ERROR_STOP=1
echo "api-role: nizam_api can log in"
