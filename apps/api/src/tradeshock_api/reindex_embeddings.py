"""Re-embed tenant document chunks with the configured semantic embedding backend.

Usage:
    python -m tradeshock_api.reindex_embeddings [--tenant-id UUID] [--batch-size 64]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from uuid import UUID

from sqlalchemy import select, text

from tradeshock_agent_runtime.embeddings import EmbeddingBackend, build_embedding_backend
from tradeshock_api.services_rag import reindex_tenant_embeddings
from tradeshock_contracts.config import AppSettings, load_settings
from tradeshock_database.models import TenantModel
from tradeshock_database.session import create_database_handle


async def _reindex_tenant(
    settings: AppSettings,
    tenant_id: UUID,
    backend: EmbeddingBackend,
    *,
    batch_size: int,
) -> dict[str, object]:
    handle = create_database_handle(
        settings.async_database_url,
        connect_timeout_seconds=settings.db_connect_timeout_seconds,
    )
    try:
        async with handle.session_factory() as session:
            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": str(tenant_id)},
            )
            stats = await reindex_tenant_embeddings(
                session, tenant_id, backend, batch_size=batch_size
            )
            await session.commit()
            return {"tenant_id": str(tenant_id), **stats}
    finally:
        await handle.dispose()


async def reindex_database(
    settings: AppSettings,
    *,
    tenant_id: UUID | None = None,
    batch_size: int = 64,
) -> dict[str, object]:
    """Reindex one tenant or every tenant in the configured database."""
    backend = build_embedding_backend(settings)
    if tenant_id is not None:
        tenant_ids = [tenant_id]
    else:
        handle = create_database_handle(
            settings.async_database_url,
            connect_timeout_seconds=settings.db_connect_timeout_seconds,
        )
        try:
            async with handle.session_factory() as session:
                tenant_ids = list((await session.execute(select(TenantModel.id))).scalars().all())
        finally:
            await handle.dispose()

    tenants: list[dict[str, object]] = []
    for tid in tenant_ids:
        tenants.append(await _reindex_tenant(settings, tid, backend, batch_size=batch_size))
    return {
        "embedding_backend": settings.embedding_backend,
        "embedding_model": backend.model_name,
        "tenants": tenants,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Re-embed tenant document chunks with the active embedding model."
    )
    parser.add_argument("--tenant-id", type=UUID, default=None)
    parser.add_argument("--batch-size", type=int, default=64)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    result = asyncio.run(
        reindex_database(load_settings(), tenant_id=args.tenant_id, batch_size=args.batch_size)
    )
    sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
