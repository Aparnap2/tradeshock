"""Pure Phase 6 mitigation option generator and transparent ranking engine."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class RankingWeights:
    """Configurable transparent weights summing to 1.0."""

    cost_weight: Decimal = Decimal("0.35")
    speed_weight: Decimal = Decimal("0.35")
    risk_reduction_weight: Decimal = Decimal("0.30")


@dataclass(frozen=True, slots=True)
class MitigationOptionSpec:
    option_key: str
    title: str
    action_type: str
    estimated_cost_usd: Decimal | None
    time_to_effect_days: int
    risk_reduction_score: Decimal
    cost_score: Decimal
    speed_score: Decimal
    weighted_score: Decimal
    trade_offs: tuple[str, ...]
    preconditions: tuple[str, ...]
    requires_approval: bool


@dataclass(frozen=True, slots=True)
class _OptionDraft:
    option_key: str
    title: str
    action_type: str
    cost: Decimal
    days: int
    risk_red: Decimal
    cost_s: Decimal
    speed_s: Decimal
    trade_offs: tuple[str, ...]
    preconditions: tuple[str, ...]
    requires_approval: bool


def generate_mitigation_options(
    *,
    estimated_disruption_cost: Decimal | None,
    has_stockout_risk: bool,
    has_backup_supplier: bool,
    weights: RankingWeights | None = None,
) -> list[MitigationOptionSpec]:
    """Generate ranked, non-exclusive mitigation alternatives with trade-offs."""
    w = weights or RankingWeights()
    base_cost = estimated_disruption_cost or Decimal("0.00")

    drafts: tuple[_OptionDraft, ...] = (
        _OptionDraft(
            option_key="request_supplier_status",
            title="Send status & ETA confirmation request to affected supplier",
            action_type="draft_supplier_communication",
            cost=Decimal("0.00"),
            days=2,
            risk_red=Decimal("0.45"),
            cost_s=Decimal("1.00"),
            speed_s=Decimal("0.90"),
            trade_offs=("Does not add inventory immediately", "Depends on supplier response time"),
            preconditions=("Verified supplier contact email", "Human review of draft"),
            requires_approval=True,
        ),
        _OptionDraft(
            option_key="expedite_in_transit",
            title="Evaluate expedited freight on critical open purchase orders",
            action_type="recommend_expedite_review",
            cost=(base_cost * Decimal("0.20")).quantize(Decimal("0.01")),
            days=5,
            risk_red=Decimal("0.80") if has_stockout_risk else Decimal("0.50"),
            cost_s=Decimal("0.45"),
            speed_s=Decimal("0.85"),
            trade_offs=("Higher landed freight cost", "Carrier capacity may be constrained"),
            preconditions=("Carrier quote confirmed", "Approval bound to exact PO payload"),
            requires_approval=True,
        ),
        _OptionDraft(
            option_key="allocate_backup_supplier",
            title="Prepare split-allocation RFQ for qualified alternate supplier",
            action_type="prepare_rfq_draft",
            cost=(base_cost * Decimal("0.15")).quantize(Decimal("0.01")),
            days=14,
            risk_red=Decimal("0.85") if has_backup_supplier else Decimal("0.35"),
            cost_s=Decimal("0.65"),
            speed_s=Decimal("0.50"),
            trade_offs=("Longer onboarding if unverified", "Higher unit cost vs primary"),
            preconditions=(
                "Alternate supplier qualification complete"
                if has_backup_supplier
                else "No backup supplier on file - identify & qualify first",
            ),
            requires_approval=True,
        ),
        _OptionDraft(
            option_key="monitor_only",
            title="Hold orders and monitor event evolution for 72 hours",
            action_type="schedule_monitoring_recheck",
            cost=Decimal("0.00"),
            days=3,
            risk_red=Decimal("0.15"),
            cost_s=Decimal("1.00"),
            speed_s=Decimal("0.40"),
            trade_offs=(
                "Zero mitigation if disruption persists",
                "Buffer stock continues draining",
            ),
            preconditions=("Acceptable safety-stock runway",),
            requires_approval=False,
        ),
    )

    ranked: list[MitigationOptionSpec] = []
    for opt in drafts:
        score = (
            opt.cost_s * w.cost_weight
            + opt.speed_s * w.speed_weight
            + opt.risk_red * w.risk_reduction_weight
        ).quantize(Decimal("0.0001"))
        ranked.append(
            MitigationOptionSpec(
                option_key=opt.option_key,
                title=opt.title,
                action_type=opt.action_type,
                estimated_cost_usd=opt.cost if estimated_disruption_cost is not None else None,
                time_to_effect_days=opt.days,
                risk_reduction_score=opt.risk_red,
                cost_score=opt.cost_s,
                speed_score=opt.speed_s,
                weighted_score=score,
                trade_offs=opt.trade_offs,
                preconditions=opt.preconditions,
                requires_approval=opt.requires_approval,
            )
        )
    ranked.sort(key=lambda r: r.weighted_score, reverse=True)
    return ranked
