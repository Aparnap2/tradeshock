#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker
BACKUP_DIR="${REPO_ROOT}/.backups"
mkdir -p "$BACKUP_DIR"
OUT_FILE="${1:-${BACKUP_DIR}/tradeshock-$(date -u +%Y%m%dT%H%M%SZ).sql.gz}"

docker exec "$DB_CONTAINER_NAME" pg_dump -U "$DB_USER" -d "$DB_NAME" | gzip > "$OUT_FILE"
echo "Backup created: ${OUT_FILE}"
