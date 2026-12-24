#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

echo "TradeShock local runtime status:"
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  for name in "$DB_CONTAINER_NAME" "$API_CONTAINER_NAME" "$WORKER_CONTAINER_NAME"; do
    printf "  %-20s %s\n" "$name" "$(container_status "$name")"
  done
else
  echo "  docker               unavailable (host/remote DATABASE_URL mode supported)"
fi

if [[ -n "${DATABASE_URL:-}" ]]; then
  echo "  DATABASE_URL         configured (credentials hidden)"
else
  echo "  DATABASE_URL         using default localhost:${DB_PORT}/${DB_NAME}"
fi
