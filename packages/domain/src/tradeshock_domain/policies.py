"""Pure Phase 7 external policy engine enforcing human approval and payload binding."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from tradeshock_domain.auth import AuthContext, Role, has_permission
from tradeshock_domain.errors import AuthorizationError, ConflictError
from tradeshock_domain.idempotency import compute_payload_hash

FORBIDDEN_AUTONOMOUS_ACTIONS = frozenset(
    {
        "execute_payment",
        "autonomous_purchase",
        "autonomous_supplier_switch",
        "wire_transfer",
        "modify_erp_direct",
    }
)

APPROVAL_REQUIRED_ACTIONS = frozenset(
    {
        "draft_supplier_communication",
        "send_supplier_communication",
        "modify_purchase_order",
        "update_supplier_record",
        "recommend_expedite_review",
        "prepare_rfq_draft",
    }
)

LOW_RISK_ACTIONS = frozenset({"schedule_monitoring_recheck", "create_internal_alert"})


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    reason: str
    payload_hash: str


def evaluate_action_policy(
    *,
    action_type: str,
    payload: dict[str, Any],
    ctx: AuthContext,
) -> PolicyDecision:
    """Evaluate action authorization strictly outside any LLM."""
    payload_hash = compute_payload_hash(payload)
    if action_type in FORBIDDEN_AUTONOMOUS_ACTIONS:
        return PolicyDecision(
            allowed=False,
            requires_approval=True,
            reason=f"Action '{action_type}' is permanently forbidden by TradeShock policy.",
            payload_hash=payload_hash,
        )
    if not has_permission(ctx.role, Role.ANALYST):
        return PolicyDecision(
            allowed=False,
            requires_approval=True,
            reason="Viewer role cannot propose or execute operational actions.",
            payload_hash=payload_hash,
        )
    if action_type in APPROVAL_REQUIRED_ACTIONS:
        return PolicyDecision(
            allowed=True,
            requires_approval=True,
            reason="Consequential action requires explicit human approval bound to payload hash.",
            payload_hash=payload_hash,
        )
    if action_type in LOW_RISK_ACTIONS:
        return PolicyDecision(
            allowed=True,
            requires_approval=False,
            reason="Low-risk internal action permitted.",
            payload_hash=payload_hash,
        )
    return PolicyDecision(
        allowed=False,
        requires_approval=True,
        reason=f"Unknown action type '{action_type}' denied by default-deny policy.",
        payload_hash=payload_hash,
    )


def verify_approval_binding(
    *,
    approval_status: str,
    approved_payload_hash: str,
    current_payload: dict[str, Any],
    expires_at: datetime,
    now: datetime | None = None,
) -> None:
    """Fail closed if approval is missing, expired, revoked, or payload hash drifted."""
    check_time = now or datetime.now(UTC)
    exp = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=UTC)
    if approval_status != "approved":
        raise AuthorizationError(f"Action requires approved status (got '{approval_status}').")
    if check_time >= exp:
        raise AuthorizationError("Action approval has expired; fresh approval required.")
    current_hash = compute_payload_hash(current_payload)
    if current_hash != approved_payload_hash:
        raise ConflictError(
            "Action payload hash does not match approved payload; re-approval required."
        )
