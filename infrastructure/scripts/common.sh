#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

if [[ -f "${REPO_ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
fi

DB_CONTAINER_NAME="${DB_CONTAINER_NAME:-tradeshock-db}"
DB_IMAGE="${DB_IMAGE:-pgvector/pgvector:pg16}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-tradeshock}"
DB_USER="${DB_USER:-tradeshock}"
DB_PASSWORD="${DB_PASSWORD:-tradeshock_dev}"
DB_VOLUME_NAME="${DB_VOLUME_NAME:-tradeshock-db-data}"

API_CONTAINER_NAME="${API_CONTAINER_NAME:-tradeshock-api}"
API_IMAGE="${API_IMAGE:-tradeshock-api:local}"
API_PORT="${API_PORT:-8000}"

WORKER_CONTAINER_NAME="${WORKER_CONTAINER_NAME:-tradeshock-worker}"
WORKER_IMAGE="${WORKER_IMAGE:-tradeshock-worker:local}"

CONTAINER_MEMORY_LIMIT="${CONTAINER_MEMORY_LIMIT:-512m}"
CONTAINER_CPU_LIMIT="${CONTAINER_CPU_LIMIT:-1.0}"

require_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: docker CLI not found. Install Docker or point DATABASE_URL to a native/remote PostgreSQL instance." >&2
    exit 1
  fi
  if ! docker info >/dev/null 2>&1; then
    echo "ERROR: Docker daemon is not running or not accessible." >&2
    exit 1
  fi
}

container_status() {
  local name="$1"
  local out
  if out="$(docker inspect --format '{{.State.Status}}' "$name" 2>/dev/null)" && [[ -n "$out" ]]; then
    echo "$out"
  else
    echo "absent"
  fi
}

stop_and_remove_container() {
  local name="$1"
  local state
  state="$(container_status "$name")"
  if [[ "$state" == "absent" ]]; then
    echo "${name}: already absent."
    return 0
  fi
  if [[ "$state" == "running" ]]; then
    echo "Stopping ${name}..."
    docker stop "$name" >/dev/null
  fi
  docker rm "$name" >/dev/null
  echo "${name}: stopped and removed."
}
