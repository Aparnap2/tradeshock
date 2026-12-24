#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker
BACKUP_FILE="${1:-}"
if [[ -z "$BACKUP_FILE" || ! -f "$BACKUP_FILE" ]]; then
  echo "Usage: ./scripts/restore-db.sh <backup.sql.gz>" >&2
  exit 1
fi

gunzip -c "$BACKUP_FILE" | docker exec -i "$DB_CONTAINER_NAME" psql -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 >/dev/null
echo "Restore completed from: ${BACKUP_FILE}"
