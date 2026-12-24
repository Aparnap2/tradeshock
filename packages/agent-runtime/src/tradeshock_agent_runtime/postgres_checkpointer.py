"""Durable PostgreSQL-backed LangGraph checkpointer (survives process restarts)."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
)


def _normalize_psycopg_dsn(database_url: str) -> str:
    """Convert SQLAlchemy ``postgresql+psycopg://`` URL to a native psycopg DSN."""
    if database_url.startswith("postgresql+psycopg://"):
        return database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    return database_url


class PostgresCheckpointSaver(BaseCheckpointSaver[str]):
    """Minimal, durable LangGraph checkpointer persisted in PostgreSQL.

    Stores serialized checkpoints and pending writes in
    ``investigations.langgraph_checkpoints`` and ``investigations.langgraph_writes``
    so interrupted investigations survive API/worker restarts.
    """

    def __init__(self, database_url: str, *, connect_timeout: int = 5) -> None:
        super().__init__()
        self._dsn = _normalize_psycopg_dsn(database_url)
        self._connect_timeout = connect_timeout

    def _connect(self) -> psycopg.Connection[Any]:
        return psycopg.connect(self._dsn, connect_timeout=self._connect_timeout, autocommit=True)

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,  # noqa: ARG002
    ) -> RunnableConfig:
        configurable = config.get("configurable", {})
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        checkpoint_id = str(checkpoint["id"])
        parent_id = configurable.get("checkpoint_id")

        ckpt_type, ckpt_blob = self.serde.dumps_typed(checkpoint)
        meta_type, meta_blob = self.serde.dumps_typed(metadata)

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO investigations.langgraph_checkpoints (
                    thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id,
                    checkpoint_type, checkpoint_blob, metadata_type, metadata_blob
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id) DO UPDATE SET
                    checkpoint_type = EXCLUDED.checkpoint_type,
                    checkpoint_blob = EXCLUDED.checkpoint_blob,
                    metadata_type = EXCLUDED.metadata_type,
                    metadata_blob = EXCLUDED.metadata_blob
                """,
                (
                    thread_id,
                    checkpoint_ns,
                    checkpoint_id,
                    str(parent_id) if parent_id else None,
                    ckpt_type,
                    ckpt_blob,
                    meta_type,
                    meta_blob,
                ),
            )
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",  # noqa: ARG002
    ) -> None:
        configurable = config.get("configurable", {})
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        checkpoint_id = str(configurable["checkpoint_id"])

        with self._connect() as conn, conn.cursor() as cur:
            for idx, (channel, value) in enumerate(writes):
                val_type, val_blob = self.serde.dumps_typed(value)
                cur.execute(
                    """
                    INSERT INTO investigations.langgraph_writes (
                        thread_id, checkpoint_ns, checkpoint_id, task_id, idx,
                        channel, value_type, value_blob
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
                    DO UPDATE SET
                        channel = EXCLUDED.channel,
                        value_type = EXCLUDED.value_type,
                        value_blob = EXCLUDED.value_blob
                    """,
                    (
                        thread_id,
                        checkpoint_ns,
                        checkpoint_id,
                        task_id,
                        idx,
                        channel,
                        val_type,
                        val_blob,
                    ),
                )

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        configurable = config.get("configurable", {})
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        requested_id = configurable.get("checkpoint_id")

        with self._connect() as conn, conn.cursor() as cur:
            if requested_id:
                cur.execute(
                    """
                    SELECT checkpoint_id, parent_checkpoint_id,
                           checkpoint_type, checkpoint_blob, metadata_type, metadata_blob
                    FROM investigations.langgraph_checkpoints
                    WHERE thread_id = %s AND checkpoint_ns = %s AND checkpoint_id = %s
                    """,
                    (thread_id, checkpoint_ns, str(requested_id)),
                )
            else:
                cur.execute(
                    """
                    SELECT checkpoint_id, parent_checkpoint_id,
                           checkpoint_type, checkpoint_blob, metadata_type, metadata_blob
                    FROM investigations.langgraph_checkpoints
                    WHERE thread_id = %s AND checkpoint_ns = %s
                    ORDER BY created_at DESC, checkpoint_id DESC
                    LIMIT 1
                    """,
                    (thread_id, checkpoint_ns),
                )
            row = cur.fetchone()
            if row is None:
                return None
            ckpt_id, parent_id, ckpt_type, ckpt_blob, meta_type, meta_blob = row
            cur.execute(
                """
                SELECT task_id, channel, value_type, value_blob
                FROM investigations.langgraph_writes
                WHERE thread_id = %s AND checkpoint_ns = %s AND checkpoint_id = %s
                ORDER BY task_id, idx
                """,
                (thread_id, checkpoint_ns, ckpt_id),
            )
            writes = [
                (w_task, w_chan, self.serde.loads_typed((w_type, bytes(w_blob))))
                for w_task, w_chan, w_type, w_blob in cur.fetchall()
            ]

        checkpoint: Checkpoint = self.serde.loads_typed((ckpt_type, bytes(ckpt_blob)))
        metadata: CheckpointMetadata = self.serde.loads_typed((meta_type, bytes(meta_blob)))
        parent_config: RunnableConfig | None = (
            {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": parent_id,
                }
            }
            if parent_id
            else None
        )
        return CheckpointTuple(
            config={
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": ckpt_id,
                }
            },
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=writes,
        )

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,  # noqa: ARG002
        before: RunnableConfig | None = None,  # noqa: ARG002
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        if config is None:
            return
        configurable = config.get("configurable", {})
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        max_rows = limit if limit is not None else 20

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT checkpoint_id
                FROM investigations.langgraph_checkpoints
                WHERE thread_id = %s AND checkpoint_ns = %s
                ORDER BY created_at DESC, checkpoint_id DESC
                LIMIT %s
                """,
                (thread_id, checkpoint_ns, max_rows),
            )
            ids = [str(r[0]) for r in cur.fetchall()]
        for cid in ids:
            tup = self.get_tuple(
                {
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_ns": checkpoint_ns,
                        "checkpoint_id": cid,
                    }
                }
            )
            if tup is not None:
                yield tup
