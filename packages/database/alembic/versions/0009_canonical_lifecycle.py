"""Canonical disruption investigation lifecycle phase persistence.

Revision ID: 0009_canonical_lifecycle
Revises: 0008_supplier_disruption_mvp
Create Date: 2026-12-25
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_canonical_lifecycle"
down_revision: str | Sequence[str] | None = "0008_supplier_disruption_mvp"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PHASES = (
    "detected",
    "corroborated",
    "exposure_scoped",
    "stockout_scored",
    "investigated",
    "decision_ready",
    "approved",
    "dispatched",
    "verified",
    "needs_more_evidence",
    "closed_no_exposure",
    "failed",
)
_CHECK_NAME = "ck_investigations_lifecycle_phase"


def upgrade() -> None:
    """Add canonical lifecycle phase and reason to investigations with legacy backfill."""
    op.add_column(
        "investigations",
        sa.Column(
            "lifecycle_phase",
            sa.String(32),
            nullable=False,
            server_default="detected",
        ),
        schema="investigations",
    )
    op.add_column(
        "investigations",
        sa.Column("lifecycle_reason", sa.Text(), nullable=True),
        schema="investigations",
    )
    phases_sql = ", ".join(f"'{phase}'" for phase in _PHASES)
    op.execute(
        f"ALTER TABLE investigations.investigations "
        f"ADD CONSTRAINT {_CHECK_NAME} CHECK (lifecycle_phase IN ({phases_sql}))"
    )
    # Preserve terminal/branch meaning of pre-existing rows without inventing progress.
    op.execute(
        """
        UPDATE investigations.investigations
        SET lifecycle_phase = CASE
            WHEN status = 'closed_no_exposure' THEN 'closed_no_exposure'
            WHEN status = 'failed' THEN 'failed'
            WHEN status = 'decision_ready' THEN 'decision_ready'
            WHEN status = 'needs_more_evidence' THEN 'needs_more_evidence'
            ELSE 'detected'
        END,
        lifecycle_reason = COALESCE(failure_reason, summary, NULLIF(status, 'triggered'))
        WHERE lifecycle_phase = 'detected'
        """
    )


def downgrade() -> None:
    """Remove canonical lifecycle phase columns from investigations."""
    op.execute(f"ALTER TABLE investigations.investigations DROP CONSTRAINT IF EXISTS {_CHECK_NAME}")
    op.drop_column("investigations", "lifecycle_reason", schema="investigations")
    op.drop_column("investigations", "lifecycle_phase", schema="investigations")
