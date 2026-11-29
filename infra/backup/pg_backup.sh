#!/usr/bin/env bash
set -euo pipefail

# Non-destructive compressed PostgreSQL backup helper.
# Usage: DATABASE_URL=... ./infra/backup/pg_backup.sh [output_dir]

OUTPUT_DIR="${1:-./backups}"
mkdir -p "${OUTPUT_DIR}"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_FILE="${OUTPUT_DIR}/pathpilot_${TIMESTAMP}.dump"

if [[ -n "${DATABASE_URL:-}" ]]; then
  PG_CONN="${DATABASE_URL/+psycopg/}"
  pg_dump "${PG_CONN}" --format=custom --no-owner --no-privileges --file="${BACKUP_FILE}"
else
  PGHOST="${POSTGRES_HOST:-localhost}"
  PGPORT="${POSTGRES_PORT:-5432}"
  PGUSER="${POSTGRES_USER:-pathpilot}"
  PGDATABASE="${POSTGRES_DB:-pathpilot}"
  export PGHOST PGPORT PGUSER PGDATABASE
  pg_dump --format=custom --no-owner --no-privileges --file="${BACKUP_FILE}"
fi

pg_restore --list "${BACKUP_FILE}" >/dev/null
echo "Verified PostgreSQL backup created: ${BACKUP_FILE}"
