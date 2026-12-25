"""Enforce one persisted investigation per tenant event.

Revision ID: 0010_unique_investigation_event
Revises: 0009_canonical_lifecycle
Create Date: 2026-12-25
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0010_unique_investigation_event"
down_revision: str | Sequence[str] | None = "0009_canonical_lifecycle"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CONSTRAINT = "uq_investigations_tenant_event"


def upgrade() -> None:
    """Enforce unique tenant/event investigation; duplicates must be reassessed in place."""
    op.create_unique_constraint(
        _CONSTRAINT,
        "investigations",
        ["tenant_id", "event_id"],
        schema="investigations",
    )


def downgrade() -> None:
    """Remove tenant/event investigation uniqueness."""
    op.drop_constraint(
        _CONSTRAINT,
        "investigations",
        type_="unique",
        schema="investigations",
    )
