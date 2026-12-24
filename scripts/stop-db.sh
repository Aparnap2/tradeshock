#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker
state="$(container_status "$DB_CONTAINER_NAME")"
if [[ "$state" == "running" ]]; then
  docker stop "$DB_CONTAINER_NAME" >/dev/null
  echo "${DB_CONTAINER_NAME}: stopped (data volume '${DB_VOLUME_NAME}' preserved)."
elif [[ "$state" == "absent" ]]; then
  echo "${DB_CONTAINER_NAME}: absent."
else
  echo "${DB_CONTAINER_NAME}: already ${state}."
fi
