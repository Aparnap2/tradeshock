# Backup & Restore

Scripts (Docker-based, unchanged from v0.1):

```bash
./scripts/backup-db.sh            # pg_dump | gzip -> .backups/tradeshock-<ts>.sql.gz
./scripts/restore-db.sh <file>    # restore into the configured DB container
```

Notes for v0.2:
- Dump includes pgvector embeddings (`evidence.chunk_embeddings`) and LangGraph
  checkpoints (`investigations.langgraph_*`) — a restored DB resumes
  investigations exactly where they left off.
- Validate a backup by restoring into a scratch database and running
  `TEST_POSTGRES_URL=... pytest tests/integration/test_v02_postgres.py -q`.
- `.backups/` is gitignored; never commit dumps.
- Migrations: `alembic upgrade head` / `downgrade 0005` verified on PG16 for `0006`.
