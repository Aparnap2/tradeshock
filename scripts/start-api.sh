#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker

if [[ "${1:-}" == "--build" ]] || ! docker image inspect "$API_IMAGE" >/dev/null 2>&1; then
  echo "Building ${API_IMAGE} (non-root python:3.12-slim)..."
  docker build -f "${REPO_ROOT}/infrastructure/docker/Dockerfile.api" -t "$API_IMAGE" "$REPO_ROOT"
fi

stop_and_remove_container "$API_CONTAINER_NAME" >/dev/null || true

docker run -d \
  --name "$API_CONTAINER_NAME" \
  --memory "$CONTAINER_MEMORY_LIMIT" \
  --cpus "$CONTAINER_CPU_LIMIT" \
  --env-file "${REPO_ROOT}/.env" \
  -p "127.0.0.1:${API_PORT}:8000" \
  "$API_IMAGE" >/dev/null

echo "${API_CONTAINER_NAME}: started on http://127.0.0.1:${API_PORT}"
