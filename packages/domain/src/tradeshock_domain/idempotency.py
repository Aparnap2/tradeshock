"""Deterministic hashing helpers for idempotency keys and opaque tokens."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_payload_hash(payload: dict[str, Any] | list[Any] | str | bytes) -> str:
    """Compute a stable SHA-256 hex digest for a canonicalized payload."""
    if isinstance(payload, bytes):
        raw = payload
    elif isinstance(payload, str):
        raw = payload.encode("utf-8")
    else:
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode(
            "utf-8"
        )
    return hashlib.sha256(raw).hexdigest()


def compute_token_hash(raw_token: str) -> str:
    """Hash an opaque session or credential token using SHA-256 for storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
