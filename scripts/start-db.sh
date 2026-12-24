#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=../../infrastructure/scripts/common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/infrastructure/scripts/common.sh"

require_docker

state="$(container_status "$DB_CONTAINER_NAME")"
if [[ "$state" == "running" ]]; then
  echo "${DB_CONTAINER_NAME}: already running on port ${DB_PORT}."
  exit 0
fi

if [[ "$state" != "absent" ]]; then
  docker start "$DB_CONTAINER_NAME" >/dev/null
else
  if ! docker image inspect "$DB_IMAGE" >/dev/null 2>&1; then
    echo "Image ${DB_IMAGE} not cached locally; pulling..."
    docker pull "$DB_IMAGE"
  fi
  docker run -d \
    --name "$DB_CONTAINER_NAME" \
    --memory "$CONTAINER_MEMORY_LIMIT" \
    --cpus "$CONTAINER_CPU_LIMIT" \
    -e "POSTGRES_DB=${DB_NAME}" \
    -e "POSTGRES_USER=${DB_USER}" \
    -e "POSTGRES_PASSWORD=${DB_PASSWORD}" \
    -p "127.0.0.1:${DB_PORT}:5432" \
    -v "${DB_VOLUME_NAME}:/var/lib/postgresql/data" \
    --health-cmd="pg_isready -U ${DB_USER} -d ${DB_NAME}" \
    --health-interval=5s \
    --health-timeout=5s \
    --health-retries=10 \
    "$DB_IMAGE" >/dev/null
fi

echo "Waiting for ${DB_CONTAINER_NAME} to accept connections..."
for _ in $(seq 1 30); do
  if docker exec "$DB_CONTAINER_NAME" pg_isready -U "$DB_USER" -d "$DB_NAME" >/dev/null 2>&1; then
    echo "${DB_CONTAINER_NAME}: ready at postgresql+psycopg://${DB_USER}:***@127.0.0.1:${DB_PORT}/${DB_NAME}"
    exit 0
  fi
  sleep 1
done

echo "ERROR: ${DB_CONTAINER_NAME} did not become ready in time." >&2
docker logs --tail 25 "$DB_CONTAINER_NAME" >&2 || true
exit 1
