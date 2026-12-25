"""Shared SQLite test-DB helper flattening PostgreSQL schemas via schema_translate_map."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from tradeshock_database.lifecycle_models import (
    ActionDispatchModel,  # noqa: F401
    ActionRequestModel,  # noqa: F401
    ConnectorRunModel,  # noqa: F401
    DocumentChunkModel,  # noqa: F401
    DocumentModel,  # noqa: F401
    EventCorroborationModel,  # noqa: F401
    EventModel,  # noqa: F401
    EventSourceModel,  # noqa: F401
    EvidenceItemModel,  # noqa: F401
    InvestigationModel,  # noqa: F401
    MLModelVersionModel,  # noqa: F401
    MLPredictionModel,  # noqa: F401
    MonitoringAlertModel,  # noqa: F401
    MonitoringNotificationModel,  # noqa: F401
    MonitoringRuleModel,  # noqa: F401
    RecommendationModel,  # noqa: F401
    ScenarioRunModel,  # noqa: F401
)
from tradeshock_database.models import Base
from tradeshock_database.session import DatabaseHandle
from tradeshock_database.supply_chain_models import (
    CustomerCommitmentModel,  # noqa: F401
    CustomerModel,  # noqa: F401
    ImportBatchModel,  # noqa: F401
    InventoryPositionModel,  # noqa: F401
    MaterialModel,  # noqa: F401
    ProductModel,  # noqa: F401
    PurchaseOrderLineModel,  # noqa: F401
    PurchaseOrderModel,  # noqa: F401
    RecordVersionModel,  # noqa: F401
    ShipmentModel,  # noqa: F401
    SkuModel,  # noqa: F401
    SupplierContractModel,  # noqa: F401
    SupplierModel,  # noqa: F401
    SupplierProductModel,  # noqa: F401
    SupplierSiteModel,  # noqa: F401
    WarehouseModel,  # noqa: F401
)

_SCHEMA_MAP: dict[str | None, str | None] = {
    schema: None
    for schema in (
        "identity",
        "audit",
        "observability",
        "business",
        "sources",
        "events",
        "investigations",
        "evidence",
        "scenarios",
        "recommendations",
        "actions",
        "ml",
        "monitoring",
    )
}


async def make_sqlite_test_db() -> DatabaseHandle:
    """Create an in-memory SQLite DatabaseHandle supporting all 12 schemas."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        execution_options={"schema_translate_map": _SCHEMA_MAP},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return DatabaseHandle(engine=engine, session_factory=session_factory)
