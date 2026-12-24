#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker

if [[ "${1:-}" == "--build" ]] || ! docker image inspect "$WORKER_IMAGE" >/dev/null 2>&1; then
  echo "Building ${WORKER_IMAGE} (non-root python:3.12-slim)..."
  docker build -f "${REPO_ROOT}/infrastructure/docker/Dockerfile.worker" -t "$WORKER_IMAGE" "$REPO_ROOT"
fi

stop_and_remove_container "$WORKER_CONTAINER_NAME" >/dev/null || true

docker run --rm \
  --name "$WORKER_CONTAINER_NAME" \
  --memory "$CONTAINER_MEMORY_LIMIT" \
  --cpus "$CONTAINER_CPU_LIMIT" \
  "$WORKER_IMAGE"
