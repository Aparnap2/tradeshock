"""Phases 2-8 FastAPI routes: events, exposure, investigations, scenarios, actions, ML, audit."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_agent_runtime.investigation_graph import (
    GroundedClaim,
    InvestigationGraphState,
    build_investigation_graph,
    verify_claim_citations,
)
from tradeshock_agent_runtime.postgres_checkpointer import PostgresCheckpointSaver
from tradeshock_api.deps import get_auth_context, get_db_session, get_settings, require_min_role
from tradeshock_contracts.config import AppSettings
from tradeshock_contracts.lifecycle import (
    ActionApproveRequest,
    ActionCreateRequest,
    ActionExecuteRequest,
    ActionResponse,
    AuditEventResponse,
    EventIngestRequest,
    EventResponse,
    EventReviewRequest,
    EventSourceCreateRequest,
    EventSourceResponse,
    EvidenceResponse,
    ExposureGapResponse,
    ExposureMatchResponse,
    ExposureResponse,
    InvestigationCreateRequest,
    InvestigationResponse,
    MLModelVersionResponse,
    RecommendationDecisionRequest,
    RecommendationResponse,
    ScenarioCreateRequest,
    ScenarioResponse,
    UsageRecordResponse,
)
from tradeshock_database.lifecycle_models import (
    ActionRequestModel,
    EventModel,
    EventSourceModel,
    EvidenceItemModel,
    InvestigationModel,
    MLModelVersionModel,
    RecommendationModel,
    ScenarioRunModel,
)
from tradeshock_database.repositories import AuditRepository, UsageRepository
from tradeshock_database.supply_chain_models import (
    InventoryPositionModel,
    PurchaseOrderModel,
    SkuModel,
    SupplierModel,
    SupplierSiteModel,
)
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.errors import AuthorizationError, ConflictError, NotFoundError
from tradeshock_domain.events import compute_event_fingerprint, extract_event_entities
from tradeshock_domain.exposure import EventSnapshot, SupplierSnapshot, map_event_exposure
from tradeshock_domain.idempotency import compute_payload_hash
from tradeshock_domain.impact import (
    FORMULA_VERSION,
    SkuExposureInput,
    calculate_sku_impact,
    compare_scenarios,
)
from tradeshock_domain.policies import evaluate_action_policy, verify_approval_binding
from tradeshock_domain.recommendations import generate_mitigation_options
from tradeshock_domain.security import analyze_untrusted_text, validate_outbound_url

router = APIRouter(prefix="/api/v1", tags=["lifecycle"])


def _to_event_resp(m: EventModel, *, deduplicated: bool = False) -> EventResponse:
    return EventResponse(
        id=m.id,
        title=m.title,
        category=m.category,
        severity=m.severity,
        fingerprint=m.fingerprint,
        countries=list(m.countries),
        port_codes=list(m.port_codes),
        keywords=list(m.keywords),
        prompt_injection_suspected=m.prompt_injection_suspected,
        duplicate_count=m.duplicate_count,
        review_status=m.review_status,
        published_at=m.published_at,
        retrieved_at=m.retrieved_at,
        is_synthetic=m.is_synthetic,
        deduplicated=deduplicated,
    )


def _to_action_resp(m: ActionRequestModel) -> ActionResponse:
    return ActionResponse(
        id=m.id,
        recommendation_id=m.recommendation_id,
        action_type=m.action_type,
        payload=m.payload,
        payload_hash=m.payload_hash,
        idempotency_key=m.idempotency_key,
        approval_status=m.approval_status,
        approved_payload_hash=m.approved_payload_hash,
        approval_expires_at=m.approval_expires_at,
        execution_status=m.execution_status,
        dry_run=m.dry_run,
        execution_result=m.execution_result,
        verification_status=m.verification_status,
        verification_evidence=m.verification_evidence,
        attempts=m.attempts,
        last_error=m.last_error,
        created_at=m.created_at,
    )


async def _compute_exposure(
    session: AsyncSession, tenant_id: UUID, event: EventModel
) -> tuple[ExposureResponse, list[UUID]]:
    sup_rows = (
        (await session.execute(select(SupplierModel).where(SupplierModel.tenant_id == tenant_id)))
        .scalars()
        .all()
    )
    site_rows = (
        (
            await session.execute(
                select(SupplierSiteModel).where(SupplierSiteModel.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    sites_by_sup: dict[UUID, list[tuple[str | None, str | None, str | None]]] = {}
    for st in site_rows:
        sites_by_sup.setdefault(st.supplier_id, []).append(
            (st.country_code, st.region, st.port_code)
        )
    snapshots = [
        SupplierSnapshot(
            id=str(s.id),
            name=s.name,
            country_code=s.country_code,
            criticality=s.criticality,
            substitutability=s.substitutability,
            sites=tuple(sites_by_sup.get(s.id, [])),
        )
        for s in sup_rows
    ]
    ev_snap = EventSnapshot(
        id=str(event.id),
        title=event.title,
        category=event.category,
        severity=event.severity,
        countries=tuple(event.countries),
        port_codes=tuple(event.port_codes),
        mentioned_supplier_names=tuple(
            s.name for s in sup_rows if s.name.lower() in event.title.lower()
        ),
    )
    mapped = map_event_exposure(ev_snap, snapshots)
    sup_ids = [UUID(m.supplier_id) for m in mapped.affected_suppliers]

    po_count = 0
    po_value: Decimal | None = None
    sku_codes: list[str] = []
    if sup_ids:
        pos = (
            (
                await session.execute(
                    select(PurchaseOrderModel).where(
                        PurchaseOrderModel.tenant_id == tenant_id,
                        PurchaseOrderModel.supplier_id.in_(sup_ids),
                        PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        po_count = len(pos)
        vals = [p.total_value for p in pos if p.total_value is not None]
        po_value = sum(vals, Decimal("0.00")) if vals else None
        sku_ids = list({p.sku_id for p in pos})
        if sku_ids:
            skus = (
                (
                    await session.execute(
                        select(SkuModel).where(
                            SkuModel.tenant_id == tenant_id, SkuModel.id.in_(sku_ids)
                        )
                    )
                )
                .scalars()
                .all()
            )
            sku_codes = sorted({k.sku_code for k in skus})

    resp = ExposureResponse(
        event_id=event.id,
        overall_confidence=mapped.overall_confidence,
        affected_suppliers=[
            ExposureMatchResponse(
                supplier_id=m.supplier_id,
                supplier_name=m.supplier_name,
                exposure_type=m.exposure_type,
                confidence=m.confidence,
                reasons=list(m.reasons),
                criticality=m.criticality,
                substitutability=m.substitutability,
            )
            for m in mapped.affected_suppliers
        ],
        affected_po_count=po_count,
        affected_po_value=po_value,
        affected_sku_codes=sku_codes,
        gaps=[
            ExposureGapResponse(
                entity_type=g.entity_type,
                entity_id=g.entity_id,
                missing_reason=g.missing_reason,
            )
            for g in mapped.gaps
        ],
    )
    return resp, sup_ids


# --- Sources & Events (Phase 2) ---


@router.post("/sources", response_model=EventSourceResponse, status_code=status.HTTP_201_CREATED)
async def create_source(
    body: EventSourceCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EventSourceResponse:
    safe_url = validate_outbound_url(body.endpoint_url) if body.endpoint_url else None
    src = EventSourceModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        name=body.name.strip(),
        source_type=body.source_type,
        endpoint_url=safe_url,
        reliability_score=body.reliability_score,
        license_note=body.license_note,
        is_synthetic=body.is_synthetic,
    )
    session.add(src)
    await session.commit()
    return EventSourceResponse(
        id=src.id,
        name=src.name,
        source_type=src.source_type,
        endpoint_url=src.endpoint_url,
        reliability_score=src.reliability_score,
        license_note=src.license_note,
        status=src.status,
        is_synthetic=src.is_synthetic,
        last_polled_at=src.last_polled_at,
    )


@router.get("/sources", response_model=list[EventSourceResponse])
async def list_sources(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[EventSourceResponse]:
    rows = (
        (
            await session.execute(
                select(EventSourceModel).where(EventSourceModel.tenant_id == ctx.tenant_id)
            )
        )
        .scalars()
        .all()
    )
    return [
        EventSourceResponse(
            id=r.id,
            name=r.name,
            source_type=r.source_type,
            endpoint_url=r.endpoint_url,
            reliability_score=r.reliability_score,
            license_note=r.license_note,
            status=r.status,
            is_synthetic=r.is_synthetic,
            last_polled_at=r.last_polled_at,
        )
        for r in rows
    ]


@router.post("/events/ingest", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def ingest_event(
    body: EventIngestRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EventResponse:
    if body.source_url:
        validate_outbound_url(body.source_url)
    if body.source_id is not None:
        owned_src = (
            await session.execute(
                select(EventSourceModel.id).where(
                    EventSourceModel.id == body.source_id,
                    EventSourceModel.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if owned_src is None:
            raise NotFoundError("Event source not found.")

    fingerprint = compute_event_fingerprint(body.title, body.body)
    existing = (
        await session.execute(
            select(EventModel).where(
                EventModel.tenant_id == ctx.tenant_id,
                EventModel.fingerprint == fingerprint,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.duplicate_count += 1
        await session.commit()
        return _to_event_resp(existing, deduplicated=True)

    screen = analyze_untrusted_text(body.body)
    extracted = extract_event_entities(body.title, screen.sanitized_text)
    category = body.category or extracted.suggested_category.value
    ev = EventModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        source_id=body.source_id,
        title=body.title.strip(),
        body=body.body.strip(),
        sanitized_body=screen.sanitized_text,
        category=category,
        severity=body.severity,
        fingerprint=fingerprint,
        source_url=body.source_url,
        published_at=body.published_at,
        retrieved_at=datetime.now(UTC),
        countries=list(extracted.countries),
        port_codes=list(extracted.port_codes),
        keywords=list(extracted.keywords),
        prompt_injection_suspected=screen.injection_suspected,
        is_synthetic=body.is_synthetic,
    )
    try:
        async with session.begin_nested():
            session.add(ev)
            await session.flush()
    except IntegrityError:
        raced = (
            await session.execute(
                select(EventModel).where(
                    EventModel.tenant_id == ctx.tenant_id,
                    EventModel.fingerprint == fingerprint,
                )
            )
        ).scalar_one_or_none()
        if raced is None:
            raise
        raced.duplicate_count += 1
        await session.commit()
        return _to_event_resp(raced, deduplicated=True)

    await AuditRepository(session).record(
        event_type="events.ingested",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        payload_hash=fingerprint,
        metadata={"prompt_injection_suspected": screen.injection_suspected},
    )
    await session.commit()
    return _to_event_resp(ev, deduplicated=False)


@router.get("/events", response_model=list[EventResponse])
async def list_events(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[EventResponse]:
    rows = (
        (
            await session.execute(
                select(EventModel)
                .where(EventModel.tenant_id == ctx.tenant_id)
                .order_by(EventModel.retrieved_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return [_to_event_resp(r) for r in rows]


@router.patch("/events/{event_id}", response_model=EventResponse)
async def review_event(
    event_id: UUID,
    body: EventReviewRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EventResponse:
    ev = (
        await session.execute(
            select(EventModel).where(
                EventModel.id == event_id, EventModel.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if ev is None:
        raise NotFoundError("Event not found.")
    ev.review_status = body.review_status
    if body.severity is not None:
        ev.severity = body.severity
    await session.commit()
    return _to_event_resp(ev)


# --- Exposure (Phase 3) ---


@router.get("/exposure/events/{event_id}", response_model=ExposureResponse)
async def get_event_exposure(
    event_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ExposureResponse:
    ev = (
        await session.execute(
            select(EventModel).where(
                EventModel.id == event_id, EventModel.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if ev is None:
        raise NotFoundError("Event not found.")
    resp, _ = await _compute_exposure(session, ctx.tenant_id, ev)
    return resp


# --- Investigations, Evidence, Scenarios & Recommendations (Phases 4-6) ---


async def _collect_sku_inputs(
    session: AsyncSession, tenant_id: UUID, sup_ids: list[UUID], disruption_days: int
) -> list[SkuExposureInput]:
    if not sup_ids:
        return []
    pos = (
        (
            await session.execute(
                select(PurchaseOrderModel).where(
                    PurchaseOrderModel.tenant_id == tenant_id,
                    PurchaseOrderModel.supplier_id.in_(sup_ids),
                    PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
                )
            )
        )
        .scalars()
        .all()
    )
    if not pos:
        return []
    sku_ids = list({p.sku_id for p in pos})
    skus = {
        k.id: k
        for k in (
            await session.execute(
                select(SkuModel).where(SkuModel.tenant_id == tenant_id, SkuModel.id.in_(sku_ids))
            )
        )
        .scalars()
        .all()
    }
    invs = {
        i.sku_id: i
        for i in (
            await session.execute(
                select(InventoryPositionModel).where(
                    InventoryPositionModel.tenant_id == tenant_id,
                    InventoryPositionModel.sku_id.in_(sku_ids),
                )
            )
        )
        .scalars()
        .all()
    }
    grouped_qty: dict[UUID, Decimal] = {}
    grouped_val: dict[UUID, Decimal] = {}
    for po in pos:
        if po.quantity is not None:
            grouped_qty[po.sku_id] = grouped_qty.get(po.sku_id, Decimal("0")) + po.quantity
        if po.total_value is not None:
            grouped_val[po.sku_id] = grouped_val.get(po.sku_id, Decimal("0")) + po.total_value

    items: list[SkuExposureInput] = []
    for sku_id in sku_ids:
        sku = skus.get(sku_id)
        if sku is None:
            continue
        inv = invs.get(sku_id)
        available = (
            inv.on_hand_qty - (inv.reserved_qty or Decimal("0"))
            if inv and inv.on_hand_qty is not None
            else None
        )
        items.append(
            SkuExposureInput(
                sku_code=sku.sku_code,
                available_inventory=available,
                avg_daily_demand=inv.avg_daily_demand if inv else None,
                unit_cost=sku.unit_cost,
                selling_price=sku.selling_price,
                currency=sku.currency,
                affected_po_qty=grouped_qty.get(sku_id),
                affected_po_value=grouped_val.get(sku_id),
                disruption_days=disruption_days,
            )
        )
    return items


@router.post(
    "/investigations", response_model=InvestigationResponse, status_code=status.HTTP_201_CREATED
)
async def create_investigation(
    body: InvestigationCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    settings: Annotated[AppSettings, Depends(get_settings)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> InvestigationResponse:
    ev = (
        await session.execute(
            select(EventModel).where(
                EventModel.id == body.event_id, EventModel.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if ev is None:
        raise NotFoundError("Event not found.")

    exposure, sup_ids = await _compute_exposure(session, ctx.tenant_id, ev)
    inv = InvestigationModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        event_id=ev.id,
        status="triggered",
        thread_id=f"inv-{uuid4()}",
        budget_tokens=body.budget_tokens,
        exposure_snapshot=exposure.model_dump(mode="json"),
    )
    session.add(inv)
    await session.flush()

    ev_item = EvidenceItemModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        investigation_id=inv.id,
        source_type="event",
        source_ref=ev.source_url or f"event:{ev.id}",
        excerpt=ev.sanitized_body[:500],
        claim_type="fact",
        reliability_score=Decimal("0.85"),
        content_hash=ev.fingerprint,
    )
    session.add(ev_item)
    evidence_items = [ev_item]

    if body.include_conflict_demo:
        conflict_item = EvidenceItemModel(
            id=uuid4(),
            tenant_id=ctx.tenant_id,
            investigation_id=inv.id,
            source_type="secondary_report",
            source_ref="secondary:port-notice",
            excerpt="Secondary notice reports partial berth reopening within 5 days.",
            claim_type="fact",
            reliability_score=Decimal("0.55"),
            content_hash=compute_payload_hash("partial-reopening"),
            conflicts_with_id=ev_item.id,
        )
        session.add(conflict_item)
        evidence_items.append(conflict_item)
    await session.flush()

    checkpointer = (
        PostgresCheckpointSaver(settings.async_database_url)
        if settings.async_database_url.startswith("postgresql")
        else None
    )
    graph = build_investigation_graph(checkpointer=checkpointer)
    state = InvestigationGraphState(
        tenant_id=ctx.tenant_id,
        investigation_id=inv.id,
        event_summary=ev.title,
        affected_supplier_count=len(sup_ids),
        evidence_ids=[str(e.id) for e in evidence_items],
        has_conflicts=body.include_conflict_demo,
    )
    def _invoke_graph() -> Any:
        return graph.invoke(state, config={"configurable": {"thread_id": inv.thread_id}})

    result = await asyncio.to_thread(_invoke_graph)

    # Validate grounded claims strictly against persisted evidence IDs.
    accepted, rejected = verify_claim_citations(
        claims=[
            GroundedClaim(
                claim_type="inference",
                statement=result["summary"],
                cited_evidence_ids=(str(ev_item.id),),
                grounded=True,
            )
        ],
        valid_evidence_ids={str(e.id) for e in evidence_items},
    )
    inv.status = result["status"]
    inv.confidence = result["confidence"]
    inv.has_conflicts = body.include_conflict_demo
    inv.tokens_used = result["tokens_used"]
    inv.steps_executed = result["steps_executed"]
    inv.summary = accepted[0].statement if accepted else "Claim rejected due to missing citation."
    inv.trace_log = [{"step": t, "rejected_claims": rejected} for t in result["trace"]]

    # Deterministic impact calculation + scenario snapshot + ranked recommendations.
    sku_inputs = await _collect_sku_inputs(session, ctx.tenant_id, sup_ids, body.disruption_days)
    sku_impacts = [calculate_sku_impact(i) for i in sku_inputs]
    total_cost_vals = [
        r.total_estimated_disruption_cost
        for r in sku_impacts
        if r.total_estimated_disruption_cost is not None
    ]
    total_cost = sum(total_cost_vals, Decimal("0.00")) if total_cost_vals else None
    has_stockout = any(r.stockout_days is not None and r.stockout_days > 0 for r in sku_impacts)
    missing_all = sorted({m for r in sku_impacts for m in r.missing_inputs})
    scenario = ScenarioRunModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        investigation_id=inv.id,
        name=f"Base {body.disruption_days}d disruption",
        formula_version=FORMULA_VERSION,
        inputs_snapshot={"disruption_days": body.disruption_days, "sku_count": len(sku_inputs)},
        outputs_snapshot={
            "total_estimated_disruption_cost": str(total_cost) if total_cost is not None else None,
            "skus": [
                {
                    "sku_code": r.sku_code,
                    "coverage_days": str(r.coverage_days) if r.coverage_days is not None else None,
                    "shortage_units": (
                        str(r.potential_shortage_units)
                        if r.potential_shortage_units is not None
                        else None
                    ),
                    "stockout_days": str(r.stockout_days) if r.stockout_days is not None else None,
                    "po_value_at_risk": (
                        str(r.po_value_at_risk) if r.po_value_at_risk is not None else None
                    ),
                    "revenue_at_risk": (
                        str(r.revenue_at_risk) if r.revenue_at_risk is not None else None
                    ),
                    "total_cost": (
                        str(r.total_estimated_disruption_cost)
                        if r.total_estimated_disruption_cost is not None
                        else None
                    ),
                }
                for r in sku_impacts
            ],
        },
        missing_inputs=missing_all,
    )
    session.add(scenario)
    await session.flush()

    if sup_ids:
        all_sups = (
            (
                await session.execute(
                    select(SupplierModel).where(SupplierModel.tenant_id == ctx.tenant_id)
                )
            )
            .scalars()
            .all()
        )
        has_backup = len(all_sups) > len(sup_ids)
        options = generate_mitigation_options(
            estimated_disruption_cost=total_cost,
            has_stockout_risk=has_stockout,
            has_backup_supplier=has_backup,
        )
        for opt in options:
            session.add(
                RecommendationModel(
                    id=uuid4(),
                    tenant_id=ctx.tenant_id,
                    investigation_id=inv.id,
                    option_key=opt.option_key,
                    title=opt.title,
                    action_type=opt.action_type,
                    weighted_score=opt.weighted_score,
                    estimated_cost_usd=opt.estimated_cost_usd,
                    time_to_effect_days=opt.time_to_effect_days,
                    trade_offs=list(opt.trade_offs),
                    preconditions=list(opt.preconditions),
                    requires_approval=opt.requires_approval,
                    lineage={
                        "evidence_ids": [str(e.id) for e in evidence_items],
                        "scenario_id": str(scenario.id),
                        "formula_version": FORMULA_VERSION,
                    },
                )
            )
    await session.commit()
    return InvestigationResponse(
        id=inv.id,
        event_id=inv.event_id,
        status=inv.status,
        thread_id=inv.thread_id,
        confidence=inv.confidence,
        has_conflicts=inv.has_conflicts,
        budget_tokens=inv.budget_tokens,
        tokens_used=inv.tokens_used,
        steps_executed=inv.steps_executed,
        summary=inv.summary,
        exposure_snapshot=inv.exposure_snapshot,
        trace_log=inv.trace_log,
        evidence=[
            EvidenceResponse(
                id=e.id,
                source_type=e.source_type,
                source_ref=e.source_ref,
                excerpt=e.excerpt,
                claim_type=e.claim_type,
                reliability_score=e.reliability_score,
                conflicts_with_id=e.conflicts_with_id,
            )
            for e in evidence_items
        ],
        created_at=inv.created_at,
    )


@router.get("/investigations", response_model=list[InvestigationResponse])
async def list_investigations(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[InvestigationResponse]:
    invs = (
        (
            await session.execute(
                select(InvestigationModel)
                .where(InvestigationModel.tenant_id == ctx.tenant_id)
                .order_by(InvestigationModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    if not invs:
        return []
    inv_ids = [inv.id for inv in invs]
    all_ev_rows = (
        (
            await session.execute(
                select(EvidenceItemModel).where(
                    EvidenceItemModel.tenant_id == ctx.tenant_id,
                    EvidenceItemModel.investigation_id.in_(inv_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    ev_by_inv: dict[UUID, list[EvidenceItemModel]] = {}
    for ev_row in all_ev_rows:
        ev_by_inv.setdefault(ev_row.investigation_id, []).append(ev_row)

    results: list[InvestigationResponse] = []
    for inv in invs:
        ev_rows = ev_by_inv.get(inv.id, [])
        results.append(
            InvestigationResponse(
                id=inv.id,
                event_id=inv.event_id,
                status=inv.status,
                thread_id=inv.thread_id,
                confidence=inv.confidence,
                has_conflicts=inv.has_conflicts,
                budget_tokens=inv.budget_tokens,
                tokens_used=inv.tokens_used,
                steps_executed=inv.steps_executed,
                summary=inv.summary,
                exposure_snapshot=inv.exposure_snapshot,
                trace_log=inv.trace_log,
                evidence=[
                    EvidenceResponse(
                        id=e.id,
                        source_type=e.source_type,
                        source_ref=e.source_ref,
                        excerpt=e.excerpt,
                        claim_type=e.claim_type,
                        reliability_score=e.reliability_score,
                        conflicts_with_id=e.conflicts_with_id,
                    )
                    for e in ev_rows
                ],
                created_at=inv.created_at,
            )
        )
    return results


@router.post("/scenarios", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
async def run_scenario(
    body: ScenarioCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ScenarioResponse:
    sup_ids: list[UUID] = []
    if body.investigation_id is not None:
        inv = (
            await session.execute(
                select(InvestigationModel).where(
                    InvestigationModel.id == body.investigation_id,
                    InvestigationModel.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if inv is None:
            raise NotFoundError("Investigation not found.")
        raw_sups = inv.exposure_snapshot.get("affected_suppliers", [])
        if isinstance(raw_sups, list):
            sup_ids = [UUID(str(m["supplier_id"])) for m in raw_sups if isinstance(m, dict)]
    else:
        sup_rows = (
            (
                await session.execute(
                    select(SupplierModel.id).where(SupplierModel.tenant_id == ctx.tenant_id)
                )
            )
            .scalars()
            .all()
        )
        sup_ids = list(sup_rows)

    raw_items = await _collect_sku_inputs(session, ctx.tenant_id, sup_ids, body.base_days)
    tuned = [
        SkuExposureInput(
            sku_code=i.sku_code,
            available_inventory=i.available_inventory,
            avg_daily_demand=i.avg_daily_demand,
            unit_cost=i.unit_cost,
            selling_price=i.selling_price,
            currency=i.currency,
            affected_po_qty=i.affected_po_qty,
            affected_po_value=i.affected_po_value,
            disruption_days=i.disruption_days,
            expedite_premium_rate=body.expedite_premium_rate,
            alt_sourcing_premium_rate=body.alt_sourcing_premium_rate,
        )
        for i in raw_items
    ]
    comparisons = compare_scenarios(
        tuned, best_days=body.best_days, base_days=body.base_days, worst_days=body.worst_days
    )
    run = ScenarioRunModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        investigation_id=body.investigation_id,
        name=body.name,
        formula_version=FORMULA_VERSION,
        inputs_snapshot=body.model_dump(mode="json"),
        outputs_snapshot={
            "comparisons": [
                {
                    "scenario_name": c.scenario_name,
                    "disruption_days": c.disruption_days,
                    "total_po_exposure": (
                        str(c.total_po_exposure) if c.total_po_exposure is not None else None
                    ),
                    "total_revenue_at_risk": (
                        str(c.total_revenue_at_risk)
                        if c.total_revenue_at_risk is not None
                        else None
                    ),
                    "total_disruption_cost": (
                        str(c.total_disruption_cost)
                        if c.total_disruption_cost is not None
                        else None
                    ),
                    "stockout_skus": c.stockout_skus,
                }
                for c in comparisons
            ]
        },
        missing_inputs=[],
    )
    session.add(run)
    await session.commit()
    return ScenarioResponse(
        id=run.id,
        name=run.name,
        formula_version=run.formula_version,
        inputs_snapshot=run.inputs_snapshot,
        outputs_snapshot=run.outputs_snapshot,
        missing_inputs=run.missing_inputs,
        created_at=run.created_at,
    )


@router.get("/scenarios", response_model=list[ScenarioResponse])
async def list_scenarios(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ScenarioResponse]:
    rows = (
        (
            await session.execute(
                select(ScenarioRunModel)
                .where(ScenarioRunModel.tenant_id == ctx.tenant_id)
                .order_by(ScenarioRunModel.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        ScenarioResponse(
            id=r.id,
            name=r.name,
            formula_version=r.formula_version,
            inputs_snapshot=r.inputs_snapshot,
            outputs_snapshot=r.outputs_snapshot,
            missing_inputs=list(r.missing_inputs),
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/recommendations", response_model=list[RecommendationResponse])
async def list_recommendations(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[RecommendationResponse]:
    rows = (
        (
            await session.execute(
                select(RecommendationModel)
                .where(RecommendationModel.tenant_id == ctx.tenant_id)
                .order_by(RecommendationModel.weighted_score.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        RecommendationResponse(
            id=r.id,
            investigation_id=r.investigation_id,
            option_key=r.option_key,
            title=r.title,
            action_type=r.action_type,
            weighted_score=r.weighted_score,
            estimated_cost_usd=r.estimated_cost_usd,
            time_to_effect_days=r.time_to_effect_days,
            trade_offs=list(r.trade_offs),
            preconditions=list(r.preconditions),
            requires_approval=r.requires_approval,
            decision_status=r.decision_status,
            rejection_reason=r.rejection_reason,
            lineage=r.lineage,
        )
        for r in rows
    ]


@router.patch("/recommendations/{rec_id}", response_model=RecommendationResponse)
async def decide_recommendation(
    rec_id: UUID,
    body: RecommendationDecisionRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RecommendationResponse:
    r = (
        await session.execute(
            select(RecommendationModel).where(
                RecommendationModel.id == rec_id,
                RecommendationModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if r is None:
        raise NotFoundError("Recommendation not found.")
    r.decision_status = body.decision_status
    r.rejection_reason = body.rejection_reason
    await session.commit()
    return RecommendationResponse(
        id=r.id,
        investigation_id=r.investigation_id,
        option_key=r.option_key,
        title=r.title,
        action_type=r.action_type,
        weighted_score=r.weighted_score,
        estimated_cost_usd=r.estimated_cost_usd,
        time_to_effect_days=r.time_to_effect_days,
        trade_offs=list(r.trade_offs),
        preconditions=list(r.preconditions),
        requires_approval=r.requires_approval,
        decision_status=r.decision_status,
        rejection_reason=r.rejection_reason,
        lineage=r.lineage,
    )


# --- Human Approval, Controlled Execution & Independent Verification (Phase 7) ---


@router.post("/actions", response_model=ActionResponse, status_code=status.HTTP_201_CREATED)
async def create_action(
    body: ActionCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ActionResponse:
    existing = (
        await session.execute(
            select(ActionRequestModel).where(
                ActionRequestModel.tenant_id == ctx.tenant_id,
                ActionRequestModel.idempotency_key == body.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        if existing.payload_hash != compute_payload_hash(body.payload):
            raise ConflictError("Idempotency key reused with a different action payload.")
        return _to_action_resp(existing)

    policy = evaluate_action_policy(action_type=body.action_type, payload=body.payload, ctx=ctx)
    if not policy.allowed:
        await AuditRepository(session).record(
            event_type="action.policy_denied",
            outcome="failure",
            correlation_id=ctx.correlation_id,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user_id,
            payload_hash=policy.payload_hash,
            metadata={"action_type": body.action_type, "reason": policy.reason},
        )
        await session.commit()
        raise AuthorizationError(policy.reason)

    action = ActionRequestModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        recommendation_id=body.recommendation_id,
        action_type=body.action_type,
        payload=body.payload,
        payload_hash=policy.payload_hash,
        idempotency_key=body.idempotency_key,
        approval_status="pending" if policy.requires_approval else "approved",
        approved_payload_hash=None if policy.requires_approval else policy.payload_hash,
        approval_expires_at=(
            None if policy.requires_approval else datetime.now(UTC) + timedelta(hours=1)
        ),
        dry_run=body.dry_run,
    )
    try:
        async with session.begin_nested():
            session.add(action)
            await session.flush()
    except IntegrityError:
        raced = (
            await session.execute(
                select(ActionRequestModel).where(
                    ActionRequestModel.tenant_id == ctx.tenant_id,
                    ActionRequestModel.idempotency_key == body.idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if raced is None:
            raise
        if raced.payload_hash != policy.payload_hash:
            raise ConflictError("Idempotency key reused with a different action payload.") from None
        return _to_action_resp(raced)
    await AuditRepository(session).record(
        event_type="action.requested",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        payload_hash=action.payload_hash,
        metadata={"action_id": str(action.id), "action_type": action.action_type},
    )
    await session.commit()
    return _to_action_resp(action)


@router.get("/actions", response_model=list[ActionResponse])
async def list_actions(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ActionResponse]:
    rows = (
        (
            await session.execute(
                select(ActionRequestModel)
                .where(ActionRequestModel.tenant_id == ctx.tenant_id)
                .order_by(ActionRequestModel.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [_to_action_resp(r) for r in rows]


@router.post("/approvals/{action_id}", response_model=ActionResponse)
async def approve_action(
    action_id: UUID,
    body: ActionApproveRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ADMIN))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ActionResponse:
    action = (
        await session.execute(
            select(ActionRequestModel)
            .where(
                ActionRequestModel.id == action_id,
                ActionRequestModel.tenant_id == ctx.tenant_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if action is None:
        raise NotFoundError("Action request not found.")
    if action.execution_status == "executed":
        raise ConflictError("Cannot modify approval for an already-executed action.")
    action.approval_status = body.decision
    action.approved_by_user_id = ctx.user_id
    action.approved_payload_hash = action.payload_hash if body.decision == "approved" else None
    action.approval_expires_at = (
        datetime.now(UTC) + timedelta(seconds=body.expires_in_seconds)
        if body.decision == "approved"
        else None
    )
    await AuditRepository(session).record(
        event_type=f"action.{body.decision}",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        payload_hash=action.payload_hash,
        metadata={"action_id": str(action.id)},
    )
    await session.commit()
    return _to_action_resp(action)


@router.post("/actions/{action_id}/execute", response_model=ActionResponse)
async def execute_action(
    action_id: UUID,
    body: ActionExecuteRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ActionResponse:
    action = (
        await session.execute(
            select(ActionRequestModel)
            .where(
                ActionRequestModel.id == action_id,
                ActionRequestModel.tenant_id == ctx.tenant_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if action is None:
        raise NotFoundError("Action request not found.")
    if action.execution_status == "executed":
        return _to_action_resp(action)

    effective_payload = body.payload if body.payload is not None else action.payload
    verify_approval_binding(
        approval_status=action.approval_status,
        approved_payload_hash=action.approved_payload_hash or "",
        current_payload=effective_payload,
        expires_at=action.approval_expires_at or datetime.now(UTC),
    )
    action.attempts += 1
    action.dry_run = body.dry_run
    action.execution_status = "executed"
    mode = "dry_run_sandbox" if body.dry_run else "controlled_mock_dispatch"
    action.execution_result = {
        "mode": mode,
        "action_type": action.action_type,
        "payload_hash": action.payload_hash,
        "executed_at": datetime.now(UTC).isoformat(),
    }
    # Independent verification check confirms recorded hash matches dispatched payload.
    verified = compute_payload_hash(effective_payload) == action.approved_payload_hash
    action.verification_status = "verified" if verified else "failed"
    action.verification_evidence = {
        "verified_at": datetime.now(UTC).isoformat(),
        "hash_match": verified,
        "external_side_effect": not body.dry_run,
    }
    await AuditRepository(session).record(
        event_type="action.executed_and_verified",
        outcome="success" if verified else "failure",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        payload_hash=action.payload_hash,
        metadata={"mode": mode, "verified": verified},
    )
    await session.commit()
    return _to_action_resp(action)


# --- ML Registry (Phase 8) ---


@router.get("/models", response_model=list[MLModelVersionResponse])
async def list_models(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[MLModelVersionResponse]:
    rows = (
        (
            await session.execute(
                select(MLModelVersionModel)
                .where(MLModelVersionModel.tenant_id == ctx.tenant_id)
                .order_by(MLModelVersionModel.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        MLModelVersionResponse(
            id=r.id,
            model_name=r.model_name,
            version=r.version,
            algorithm=r.algorithm,
            validation_scope=r.validation_scope,
            dataset_version=r.dataset_version,
            status=r.status,
            metrics=r.metrics,
            limitations=list(r.limitations),
            promoted_at=r.promoted_at,
        )
        for r in rows
    ]


@router.post(
    "/models/run-synthetic-baseline",
    response_model=MLModelVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_synthetic_ml_candidate(
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ADMIN))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MLModelVersionResponse:
    import sys
    from pathlib import Path

    repo_root = str(Path(__file__).resolve().parents[4])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from ml.pipeline import run_synthetic_delay_experiment

    report: dict[str, Any] = run_synthetic_delay_experiment()
    version = f"{report['version']}-{str(uuid4())[:6]}"
    row = MLModelVersionModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        model_name=str(report["model_name"]),
        version=version,
        algorithm=str(report["algorithm"]),
        validation_scope="synthetic_validation_only",
        dataset_version=str(report["dataset_version"]),
        status="candidate",
        metrics={
            "baseline": report["baseline"],
            "validation": report["validation"],
            "test": report["test"],
            "drift_check": report["drift_check"],
        },
        limitations=list(report["limitations"]),
    )
    session.add(row)
    await AuditRepository(session).record(
        event_type="ml.candidate_registered",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={"model_name": row.model_name, "version": version},
    )
    await session.commit()
    return MLModelVersionResponse(
        id=row.id,
        model_name=row.model_name,
        version=row.version,
        algorithm=row.algorithm,
        validation_scope=row.validation_scope,
        dataset_version=row.dataset_version,
        status=row.status,
        metrics=row.metrics,
        limitations=list(row.limitations),
        promoted_at=row.promoted_at,
    )


@router.post("/models/{model_id}/promote", response_model=MLModelVersionResponse)
async def promote_model(
    model_id: UUID,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.OWNER))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MLModelVersionResponse:
    row = (
        await session.execute(
            select(MLModelVersionModel)
            .where(
                MLModelVersionModel.id == model_id,
                MLModelVersionModel.tenant_id == ctx.tenant_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Model version not found.")
    row.status = "promoted"
    row.promoted_by_user_id = ctx.user_id
    row.promoted_at = datetime.now(UTC)
    await session.commit()
    return MLModelVersionResponse(
        id=row.id,
        model_name=row.model_name,
        version=row.version,
        algorithm=row.algorithm,
        validation_scope=row.validation_scope,
        dataset_version=row.dataset_version,
        status=row.status,
        metrics=row.metrics,
        limitations=list(row.limitations),
        promoted_at=row.promoted_at,
    )


# --- Audit & Usage/Cost ---


@router.get("/audit", response_model=list[AuditEventResponse])
async def list_audit_events(
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[AuditEventResponse]:
    rows = await AuditRepository(session).list_for_tenant(ctx.tenant_id, limit=100)
    return [
        AuditEventResponse(
            id=r.id,
            event_type=r.event_type,
            outcome=r.outcome,
            correlation_id=r.correlation_id,
            actor_user_id=r.actor_user_id,
            payload_hash=r.payload_hash,
            metadata=r.event_metadata,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/usage", response_model=list[UsageRecordResponse])
async def list_usage_records(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[UsageRecordResponse]:
    rows = await UsageRepository(session).list_for_tenant(ctx.tenant_id, limit=100)
    return [
        UsageRecordResponse(
            id=r.id,
            correlation_id=r.correlation_id,
            provider=r.provider,
            model=r.model,
            operation=r.operation,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            estimated_cost_usd=r.estimated_cost_usd,
            latency_ms=r.latency_ms,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]
