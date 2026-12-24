"""v0.2 business-context, tenant document RAG, and exposure explanation routes."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_agent_runtime.embeddings import EmbeddingBackend
from tradeshock_api.deps import (
    get_auth_context,
    get_db_session,
    get_embedding_backend,
    require_min_role,
)
from tradeshock_api.services_exposure import explain_event_exposure, exposure_overview
from tradeshock_api.services_rag import (
    delete_document,
    document_to_response,
    ingest_document,
    list_documents,
    search_documents,
)
from tradeshock_contracts.intelligence import (
    ContextSeedResponse,
    CustomerCommitmentCreateRequest,
    CustomerCommitmentResponse,
    CustomerCreateRequest,
    CustomerResponse,
    DocumentCreateRequest,
    DocumentResponse,
    DocumentSearchRequest,
    DocumentSearchResponse,
    ExposureExplanationResponse,
    ExposureOverviewResponse,
    SupplierContractCreateRequest,
    SupplierContractResponse,
    WarehouseCreateRequest,
    WarehouseResponse,
)
from tradeshock_database.lifecycle_models import EventModel
from tradeshock_database.repositories import AuditRepository
from tradeshock_database.supply_chain_models import (
    CustomerCommitmentModel,
    CustomerModel,
    SkuModel,
    SupplierContractModel,
    SupplierModel,
    WarehouseModel,
)
from tradeshock_database.supply_chain_repo import SupplyChainRepository
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.errors import NotFoundError, ValidationError
from tradeshock_domain.supply_chain import (
    normalize_country_code,
    normalize_currency_code,
    normalize_supplier_name,
)

router = APIRouter(prefix="/api/v1", tags=["context"])


def _customer_resp(m: CustomerModel) -> CustomerResponse:
    return CustomerResponse(
        id=m.id,
        name=m.name,
        normalized_name=m.normalized_name,
        country_code=m.country_code,
        is_synthetic=m.is_synthetic,
        created_at=m.created_at,
    )


def _warehouse_resp(m: WarehouseModel) -> WarehouseResponse:
    return WarehouseResponse(
        id=m.id,
        code=m.code,
        name=m.name,
        country_code=m.country_code,
        is_synthetic=m.is_synthetic,
        created_at=m.created_at,
    )


@router.get("/customers", response_model=list[CustomerResponse])
async def list_customers(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[CustomerResponse]:
    rows = (
        (
            await session.execute(
                select(CustomerModel)
                .where(CustomerModel.tenant_id == ctx.tenant_id)
                .order_by(CustomerModel.name.asc())
            )
        )
        .scalars()
        .all()
    )
    return [_customer_resp(r) for r in rows]


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    body: CustomerCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CustomerResponse:
    normalized = normalize_supplier_name(body.name)
    if not normalized:
        raise ValidationError("Customer name is invalid after normalization.")
    existing = (
        await session.execute(
            select(CustomerModel).where(
                CustomerModel.tenant_id == ctx.tenant_id,
                CustomerModel.normalized_name == normalized,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return _customer_resp(existing)
    country = normalize_country_code(body.country_code)
    if body.country_code is not None and country is None:
        raise ValidationError("country_code must be a two-letter ISO code.")
    row = CustomerModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        name=body.name.strip(),
        normalized_name=normalized,
        country_code=country,
        is_synthetic=body.is_synthetic,
    )
    session.add(row)
    await AuditRepository(session).record(
        event_type="context.customer_created",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={"customer_id": str(row.id)},
    )
    await session.commit()
    return _customer_resp(row)


@router.get("/customer-commitments", response_model=list[CustomerCommitmentResponse])
async def list_customer_commitments(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[CustomerCommitmentResponse]:
    rows = (
        await session.execute(
            select(CustomerCommitmentModel, CustomerModel.name, SkuModel.sku_code)
            .join(
                CustomerModel,
                CustomerModel.id == CustomerCommitmentModel.customer_id,
            )
            .join(SkuModel, SkuModel.id == CustomerCommitmentModel.sku_id)
            .where(
                CustomerCommitmentModel.tenant_id == ctx.tenant_id,
                CustomerModel.tenant_id == ctx.tenant_id,
                SkuModel.tenant_id == ctx.tenant_id,
            )
            .order_by(CustomerCommitmentModel.due_date.asc())
        )
    ).all()
    return [
        CustomerCommitmentResponse(
            id=m.id,
            customer_id=m.customer_id,
            customer_name=name,
            sku_id=m.sku_id,
            sku_code=sku_code,
            quantity=m.quantity,
            contracted_price=m.contracted_price,
            currency=m.currency,
            due_date=m.due_date,
            status=m.status,
            is_synthetic=m.is_synthetic,
            created_at=m.created_at,
        )
        for m, name, sku_code in rows
    ]


@router.post(
    "/customer-commitments",
    response_model=CustomerCommitmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_customer_commitment(
    body: CustomerCommitmentCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CustomerCommitmentResponse:
    customer = (
        await session.execute(
            select(CustomerModel).where(
                CustomerModel.id == body.customer_id,
                CustomerModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if customer is None:
        raise NotFoundError("Customer not found.")
    sku = (
        await session.execute(
            select(SkuModel).where(SkuModel.id == body.sku_id, SkuModel.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if sku is None:
        raise NotFoundError("SKU not found.")
    currency = normalize_currency_code(body.currency)
    if body.currency is not None and currency is None:
        raise ValidationError("currency must be a supported ISO currency code.")
    row = CustomerCommitmentModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        customer_id=customer.id,
        sku_id=sku.id,
        quantity=body.quantity,
        contracted_price=body.contracted_price,
        currency=currency,
        due_date=body.due_date,
        status=body.status,
        is_synthetic=body.is_synthetic,
    )
    session.add(row)
    await session.commit()
    return CustomerCommitmentResponse(
        id=row.id,
        customer_id=row.customer_id,
        customer_name=customer.name,
        sku_id=row.sku_id,
        sku_code=sku.sku_code,
        quantity=row.quantity,
        contracted_price=row.contracted_price,
        currency=row.currency,
        due_date=row.due_date,
        status=row.status,
        is_synthetic=row.is_synthetic,
        created_at=row.created_at,
    )


@router.get("/supplier-contracts", response_model=list[SupplierContractResponse])
async def list_supplier_contracts(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[SupplierContractResponse]:
    rows = (
        await session.execute(
            select(SupplierContractModel, SupplierModel.name)
            .join(SupplierModel, SupplierModel.id == SupplierContractModel.supplier_id)
            .where(
                SupplierContractModel.tenant_id == ctx.tenant_id,
                SupplierModel.tenant_id == ctx.tenant_id,
            )
            .order_by(SupplierContractModel.contract_ref.asc())
        )
    ).all()
    return [
        SupplierContractResponse(
            id=m.id,
            supplier_id=m.supplier_id,
            supplier_name=name,
            contract_ref=m.contract_ref,
            annual_value=m.annual_value,
            currency=m.currency,
            lead_time_days=m.lead_time_days,
            incoterm=m.incoterm,
            status=m.status,
            is_synthetic=m.is_synthetic,
            created_at=m.created_at,
        )
        for m, name in rows
    ]


@router.post(
    "/supplier-contracts",
    response_model=SupplierContractResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_supplier_contract(
    body: SupplierContractCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SupplierContractResponse:
    supplier = (
        await session.execute(
            select(SupplierModel).where(
                SupplierModel.id == body.supplier_id,
                SupplierModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if supplier is None:
        raise NotFoundError("Supplier not found.")
    existing = (
        await session.execute(
            select(SupplierContractModel).where(
                SupplierContractModel.tenant_id == ctx.tenant_id,
                SupplierContractModel.contract_ref == body.contract_ref.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ValidationError("contract_ref already exists for this tenant.")
    currency = normalize_currency_code(body.currency)
    if body.currency is not None and currency is None:
        raise ValidationError("currency must be a supported ISO currency code.")
    row = SupplierContractModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        supplier_id=supplier.id,
        contract_ref=body.contract_ref.strip(),
        annual_value=body.annual_value,
        currency=currency,
        lead_time_days=body.lead_time_days,
        incoterm=body.incoterm,
        status=body.status,
        is_synthetic=body.is_synthetic,
    )
    session.add(row)
    await session.commit()
    return SupplierContractResponse(
        id=row.id,
        supplier_id=row.supplier_id,
        supplier_name=supplier.name,
        contract_ref=row.contract_ref,
        annual_value=row.annual_value,
        currency=row.currency,
        lead_time_days=row.lead_time_days,
        incoterm=row.incoterm,
        status=row.status,
        is_synthetic=row.is_synthetic,
        created_at=row.created_at,
    )


@router.get("/warehouses", response_model=list[WarehouseResponse])
async def list_warehouses(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[WarehouseResponse]:
    rows = (
        (
            await session.execute(
                select(WarehouseModel)
                .where(WarehouseModel.tenant_id == ctx.tenant_id)
                .order_by(WarehouseModel.code.asc())
            )
        )
        .scalars()
        .all()
    )
    return [_warehouse_resp(r) for r in rows]


@router.post("/warehouses", response_model=WarehouseResponse, status_code=status.HTTP_201_CREATED)
async def create_warehouse(
    body: WarehouseCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WarehouseResponse:
    existing = (
        await session.execute(
            select(WarehouseModel).where(
                WarehouseModel.tenant_id == ctx.tenant_id,
                WarehouseModel.code == body.code.strip().upper(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return _warehouse_resp(existing)
    country = normalize_country_code(body.country_code)
    if body.country_code is not None and country is None:
        raise ValidationError("country_code must be a two-letter ISO code.")
    row = WarehouseModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        code=body.code.strip().upper(),
        name=body.name.strip(),
        country_code=country,
        is_synthetic=body.is_synthetic,
    )
    session.add(row)
    await session.commit()
    return _warehouse_resp(row)


# --- Documents / RAG ---


@router.get("/documents", response_model=list[DocumentResponse])
async def get_documents(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[DocumentResponse]:
    docs = await list_documents(session, ctx.tenant_id)
    return [document_to_response(d) for d in docs]


@router.post("/documents", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    body: DocumentCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedding_backend: Annotated[EmbeddingBackend, Depends(get_embedding_backend)],
) -> DocumentResponse:
    try:
        doc, created = await ingest_document(
            session,
            ctx.tenant_id,
            title=body.title,
            doc_type=body.doc_type,
            source_ref=body.source_ref,
            content=body.content,
            embedding_backend=embedding_backend,
            metadata=body.metadata,
            is_synthetic=body.is_synthetic,
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    if created:
        await AuditRepository(session).record(
            event_type="evidence.document_ingested",
            outcome="success",
            correlation_id=ctx.correlation_id,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user_id,
            payload_hash=doc.content_hash,
            metadata={"document_id": str(doc.id), "chunk_count": doc.chunk_count},
        )
    await session.commit()
    return document_to_response(doc)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_document(
    document_id: UUID,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    deleted = await delete_document(session, ctx.tenant_id, document_id)
    if not deleted:
        raise NotFoundError("Document not found.")
    await AuditRepository(session).record(
        event_type="evidence.document_deleted",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={"document_id": str(document_id)},
    )
    await session.commit()


@router.post("/documents/search", response_model=DocumentSearchResponse)
async def search_tenant_documents(
    body: DocumentSearchRequest,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedding_backend: Annotated[EmbeddingBackend, Depends(get_embedding_backend)],
) -> DocumentSearchResponse:
    result = await search_documents(
        session,
        ctx.tenant_id,
        query=body.query,
        embedding_backend=embedding_backend,
        top_k=body.top_k,
    )
    # Persist any lazy embedding backfill performed for a stale model.
    await session.commit()
    return result


# --- Exposure overview & explanation ---


@router.get("/exposure/overview", response_model=ExposureOverviewResponse)
async def get_exposure_overview(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ExposureOverviewResponse:
    return await exposure_overview(session, ctx.tenant_id)


@router.get("/exposure/events/{event_id}/explain", response_model=ExposureExplanationResponse)
async def get_event_exposure_explanation(
    event_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ExposureExplanationResponse:
    event = (
        await session.execute(
            select(EventModel).where(
                EventModel.id == event_id, EventModel.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if event is None:
        raise NotFoundError("Event not found.")
    return await explain_event_exposure(session, ctx.tenant_id, event)


@router.post(
    "/imports/seed-intelligence-demo",
    response_model=ContextSeedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def seed_intelligence_demo(
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ADMIN))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedding_backend: Annotated[EmbeddingBackend, Depends(get_embedding_backend)],
) -> ContextSeedResponse:
    """Seed deterministic synthetic business-context and evidence fixtures."""
    supply_repo = SupplyChainRepository(session, ctx.tenant_id)
    base_demo = await supply_repo.seed_synthetic_demo()

    suppliers = (
        (
            await session.execute(
                select(SupplierModel)
                .where(SupplierModel.tenant_id == ctx.tenant_id)
                .order_by(SupplierModel.external_code.asc())
            )
        )
        .scalars()
        .all()
    )
    skus = [sku for sku, _product in await supply_repo.list_skus()]
    customers_created = 0
    commitments_created = 0
    contracts_created = 0
    warehouses_created = 0
    documents_created = 0

    customer_rows: list[CustomerModel] = []
    existing_customers = (
        (
            await session.execute(
                select(CustomerModel).where(CustomerModel.tenant_id == ctx.tenant_id)
            )
        )
        .scalars()
        .all()
    )
    if existing_customers:
        customer_rows = list(existing_customers)
    else:
        for name, country in (
            ("Pacific Retail Group", "US"),
            ("Northstar Distribution", "CA"),
        ):
            cust = CustomerModel(
                id=uuid4(),
                tenant_id=ctx.tenant_id,
                name=name,
                normalized_name=normalize_supplier_name(name),
                country_code=country,
                is_synthetic=True,
            )
            session.add(cust)
            customer_rows.append(cust)
            customers_created += 1
        await session.flush()

    if customer_rows and skus:
        existing_commitments = (
            await session.execute(
                select(CustomerCommitmentModel.id).where(
                    CustomerCommitmentModel.tenant_id == ctx.tenant_id
                )
            )
        ).first()
        if existing_commitments is None:
            reference = date(2026, 12, 1)
            for idx, sku in enumerate(skus[:5]):
                cust = customer_rows[idx % len(customer_rows)]
                qty = Decimal("250") + Decimal(idx * 25)
                price = sku.selling_price or (
                    sku.unit_cost * Decimal("1.45") if sku.unit_cost else None
                )
                session.add(
                    CustomerCommitmentModel(
                        id=uuid4(),
                        tenant_id=ctx.tenant_id,
                        customer_id=cust.id,
                        sku_id=sku.id,
                        quantity=qty,
                        contracted_price=price,
                        currency=sku.currency,
                        due_date=reference + timedelta(days=30 + idx * 5),
                        status="open",
                        is_synthetic=True,
                    )
                )
                commitments_created += 1

    existing_refs = set(
        (
            await session.execute(
                select(SupplierContractModel.contract_ref).where(
                    SupplierContractModel.tenant_id == ctx.tenant_id
                )
            )
        )
        .scalars()
        .all()
    )
    for sup in suppliers:
        ref = f"CTR-{sup.external_code or str(sup.id)[:8]}-2026"
        if ref in existing_refs:
            continue
        annual = (
            Decimal("500000.00")
            if sup.criticality in {"critical", "high"}
            else Decimal("150000.00")
        )
        session.add(
            SupplierContractModel(
                id=uuid4(),
                tenant_id=ctx.tenant_id,
                supplier_id=sup.id,
                contract_ref=ref,
                annual_value=annual,
                currency="USD",
                lead_time_days=sup.avg_lead_time_days,
                incoterm="FOB",
                status="active",
                is_synthetic=True,
            )
        )
        contracts_created += 1

    existing_codes = set(
        (
            await session.execute(
                select(WarehouseModel.code).where(WarehouseModel.tenant_id == ctx.tenant_id)
            )
        )
        .scalars()
        .all()
    )
    for code, name in (
        ("US-WEST-DC", "West Coast Distribution Center"),
        ("US-EAST-DC", "East Coast Distribution Center"),
    ):
        if code in existing_codes:
            continue
        session.add(
            WarehouseModel(
                id=uuid4(),
                tenant_id=ctx.tenant_id,
                code=code,
                name=name,
                country_code="US",
                is_synthetic=True,
            )
        )
        warehouses_created += 1

    demo_documents: tuple[tuple[str, str, str, str], ...] = (
        (
            "Kaohsiung Port Disruption Playbook",
            "playbook",
            "playbook:kaohsiung-port-disruption",
            (
                "Synthetic fixture playbook. If Kaohsiung port (TWKHH) closes, "
                "activate alternate routings via Taichung and Taipei, expedite critical "
                "SKU-CTRL-400 inventory by air freight, and place Pacific Precision "
                "Components on daily shipment tracking. Escalate to the VP Supply Chain "
                "when single-source critical suppliers are affected for more than 7 days."
            ),
        ),
        (
            "Typhoon Contingency Policy",
            "policy",
            "policy:typhoon-contingency",
            (
                "Synthetic fixture policy. When a typhoon suspends Hai Phong (VNHPH) or "
                "Kaohsiung (TWKHH), pre-build 14 days of safety stock, shift non-critical "
                "orders to alternate suppliers, and review customer commitments due within "
                "30 days for potential delay notices."
            ),
        ),
        (
            "Supplier Contract Terms Summary",
            "contract_summary",
            "contract:supplier-terms",
            (
                "Synthetic fixture summary. Critical supplier contracts include force "
                "majeure notice obligations, expedited freight cost sharing up to 20%, and "
                "quarterly on-time delivery scorecards. Contracted customer commitments "
                "carry liquidated damages when deliveries slip beyond the due date."
            ),
        ),
    )
    for title, doc_type, source_ref, content in demo_documents:
        _doc, created = await ingest_document(
            session,
            ctx.tenant_id,
            title=title,
            doc_type=doc_type,
            source_ref=source_ref,
            content=content,
            embedding_backend=embedding_backend,
            metadata={"demo": "synthetic_intelligence", "source_ref": source_ref},
            is_synthetic=True,
        )
        if created:
            documents_created += 1

    await AuditRepository(session).record(
        event_type="context.synthetic_demo_seeded",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "customers_created": customers_created,
            "commitments_created": commitments_created,
            "contracts_created": contracts_created,
            "warehouses_created": warehouses_created,
            "documents_created": documents_created,
            "supply_chain_seeded": base_demo.is_synthetic,
        },
    )
    await session.commit()
    return ContextSeedResponse(
        scenario_name="synthetic-intelligence-context-demo",
        is_synthetic=True,
        customers_created=customers_created,
        commitments_created=commitments_created,
        contracts_created=contracts_created,
        warehouses_created=warehouses_created,
        documents_created=documents_created,
        assumptions=[
            "Synthetic business-context fixtures only - not real customer or contract data.",
            "Document corpus is synthetic and used to verify grounded retrieval/citations.",
            "Deterministic retrieval uses lexical + hash-bow-v1 embeddings (not neural semantics).",
        ],
    )
