#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker

YES=false
if [[ "${1:-}" == "--yes" || "${1:-}" == "-y" ]]; then
  YES=true
fi

if [[ "$YES" != "true" ]]; then
  if [[ ! -t 0 ]]; then
    echo "ABORTED: non-interactive reset requires --yes." >&2
    exit 1
  fi
  read -r -p "This will REMOVE local containers (${DB_CONTAINER_NAME}, ${API_CONTAINER_NAME}, ${WORKER_CONTAINER_NAME}) and volume '${DB_VOLUME_NAME}'. Continue? [y/N] " reply
  if [[ ! "$reply" =~ ^[Yy]$ ]]; then
    echo "Aborted; no local data was removed."
    exit 0
  fi
fi

stop_and_remove_container "$WORKER_CONTAINER_NAME"
stop_and_remove_container "$API_CONTAINER_NAME"
stop_and_remove_container "$DB_CONTAINER_NAME"

if docker volume inspect "$DB_VOLUME_NAME" >/dev/null 2>&1; then
  docker volume rm "$DB_VOLUME_NAME" >/dev/null
  echo "Volume '${DB_VOLUME_NAME}' removed."
else
  echo "Volume '${DB_VOLUME_NAME}' absent."
fi
