"""Controlled, persistent idempotent action receiver for operational proof.

No real supplier is ever contacted. Stores deliveries in SQLite keyed by
``idempotency_key`` so retries return the original receipt and conflicting
payloads return HTTP 409.

Usage:
    python -m tradeshock_api.action_receiver [--host 127.0.0.1] [--port 8091] [--db-path ...]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field


class DeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(min_length=1, max_length=128)
    action_type: str = Field(min_length=1, max_length=64)
    payload_hash: str = Field(min_length=64, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str = Field(default="", max_length=128)


class DeliveryResponse(BaseModel):
    receipt_id: str
    idempotency_key: str
    action_type: str
    payload_hash: str
    received_at: str
    duplicate: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)


def _init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deliveries (
                idempotency_key TEXT PRIMARY KEY,
                receipt_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                correlation_id TEXT NOT NULL,
                received_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def create_receiver_app(db_path: str | Path = "var/tradeshock-action-receiver.sqlite3") -> FastAPI:
    """Create the controlled idempotent action-receiver FastAPI app."""
    path = Path(db_path)
    _init_db(path)

    app = FastAPI(title="TradeShock Controlled Action Receiver", version="0.3.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "tradeshock-action-receiver"}

    @app.post("/deliveries", response_model=DeliveryResponse, status_code=status.HTTP_201_CREATED)
    def ingest_delivery(
        body: DeliveryRequest,
        idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> DeliveryResponse:
        key = (idempotency_key_header or body.idempotency_key).strip()
        if not key:
            raise HTTPException(status_code=400, detail="Missing idempotency key.")
        with sqlite3.connect(path) as conn:
            row = conn.execute(
                "SELECT receipt_id, action_type, payload_hash, payload_json, received_at "
                "FROM deliveries WHERE idempotency_key = ?",
                (key,),
            ).fetchone()
            if row is not None:
                receipt_id, action_type, existing_hash, payload_json, received_at = row
                if existing_hash != body.payload_hash:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Idempotency key reused with a different payload hash.",
                    )
                return DeliveryResponse(
                    receipt_id=str(receipt_id),
                    idempotency_key=key,
                    action_type=str(action_type),
                    payload_hash=str(existing_hash),
                    received_at=str(received_at),
                    duplicate=True,
                    payload=json.loads(str(payload_json)),
                )

            receipt_id = f"rcpt-{uuid4().hex}"
            received_at = datetime.now(UTC).isoformat()
            conn.execute(
                """
                INSERT INTO deliveries (
                    idempotency_key, receipt_id, action_type, payload_hash,
                    payload_json, correlation_id, received_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    key,
                    receipt_id,
                    body.action_type,
                    body.payload_hash,
                    json.dumps(body.payload, sort_keys=True),
                    body.correlation_id,
                    received_at,
                ),
            )
            conn.commit()
        return DeliveryResponse(
            receipt_id=receipt_id,
            idempotency_key=key,
            action_type=body.action_type,
            payload_hash=body.payload_hash,
            received_at=received_at,
            duplicate=False,
            payload=body.payload,
        )

    @app.get("/deliveries/{idempotency_key}", response_model=DeliveryResponse)
    def read_delivery(idempotency_key: str) -> DeliveryResponse:
        with sqlite3.connect(path) as conn:
            row = conn.execute(
                "SELECT receipt_id, action_type, payload_hash, payload_json, received_at "
                "FROM deliveries WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Delivery not found.")
        receipt_id, action_type, payload_hash, payload_json, received_at = row
        return DeliveryResponse(
            receipt_id=str(receipt_id),
            idempotency_key=idempotency_key,
            action_type=str(action_type),
            payload_hash=str(payload_hash),
            received_at=str(received_at),
            duplicate=False,
            payload=json.loads(str(payload_json)),
        )

    return app


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Run TradeShock controlled action receiver.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--db-path", default="var/tradeshock-action-receiver.sqlite3")
    args = parser.parse_args(argv)
    uvicorn.run(create_receiver_app(args.db_path), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
