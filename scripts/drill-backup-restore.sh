#!/usr/bin/env bash
# Non-destructive backup -> restore drill against a scratch database inside the PG16 container.
set -euo pipefail

CONTAINER="${DB_CONTAINER_NAME:-tradeshock-v02-pg}"
DB_USER="${DB_USER:-tradeshock}"
SOURCE_DB="${DB_NAME:-tradeshock}"
SCRATCH_DB="${SCRATCH_DB:-tradeshock_restore_drill}"
DUMP_FILE="/tmp/ts_drill_$(date +%s).dump"

cleanup() {
  docker exec "$CONTAINER" rm -f "$DUMP_FILE" >/dev/null 2>&1 || true
  docker exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS ${SCRATCH_DB};" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker exec "$CONTAINER" pg_dump -U "$DB_USER" -Fc "$SOURCE_DB" -f "$DUMP_FILE"
docker exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS ${SCRATCH_DB};" >/dev/null
docker exec "$CONTAINER" psql -U "$DB_USER" -d postgres -c "CREATE DATABASE ${SCRATCH_DB};" >/dev/null
docker exec "$CONTAINER" pg_restore -U "$DB_USER" -d "$SCRATCH_DB" --no-owner "$DUMP_FILE"

SRC_REV="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SOURCE_DB" -tAc "SELECT version_num FROM alembic_version;")"
DST_REV="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SCRATCH_DB" -tAc "SELECT version_num FROM alembic_version;")"
SRC_TABLES="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SOURCE_DB" -tAc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema');")"
DST_TABLES="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SCRATCH_DB" -tAc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema');")"
SRC_EVENTS="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SOURCE_DB" -tAc "SELECT COUNT(*) FROM events.events;")"
DST_EVENTS="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SCRATCH_DB" -tAc "SELECT COUNT(*) FROM events.events;")"
SRC_TENANTS="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SOURCE_DB" -tAc "SELECT COUNT(*) FROM identity.tenants;")"
DST_TENANTS="$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$SCRATCH_DB" -tAc "SELECT COUNT(*) FROM identity.tenants;")"

if [[ "$SRC_REV" != "$DST_REV" || "$SRC_TABLES" != "$DST_TABLES" || "$SRC_EVENTS" != "$DST_EVENTS" || "$SRC_TENANTS" != "$DST_TENANTS" ]]; then
  echo "RESTORE DRILL MISMATCH rev=${SRC_REV}/${DST_REV} tables=${SRC_TABLES}/${DST_TABLES} tenants=${SRC_TENANTS}/${DST_TENANTS} events=${SRC_EVENTS}/${DST_EVENTS}" >&2
  exit 1
fi

echo "{\"status\":\"passed\",\"alembic_revision\":\"${DST_REV}\",\"tables\":${DST_TABLES},\"tenants\":${DST_TENANTS},\"events\":${DST_EVENTS},\"scratch_db\":\"${SCRATCH_DB}\",\"primary_untouched\":true}"
