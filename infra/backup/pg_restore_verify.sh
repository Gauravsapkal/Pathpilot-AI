#!/usr/bin/env bash
set -euo pipefail

# Non-destructive archive integrity check using pg_restore --list.
# To test full restore into a scratch database:
#   pg_restore --clean --if-exists --no-owner --dbname="<scratch_db_url>" <dump_file>

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path_to_custom_dump>" >&2
  exit 1
fi

DUMP_FILE="$1"
if [[ ! -f "${DUMP_FILE}" ]]; then
  echo "Dump file not found: ${DUMP_FILE}" >&2
  exit 1
fi

pg_restore --list "${DUMP_FILE}" | head -n 25
echo "Archive TOC verification succeeded for: ${DUMP_FILE}"
