"""v0.2 tenant-scoped report catalog, JSON reports, and audited CSV export routes."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.deps import get_auth_context, get_db_session, require_min_role
from tradeshock_api.services_reports import build_report, render_report_csv
from tradeshock_contracts.intelligence import (
    ReportCatalogItem,
    ReportCatalogResponse,
    ReportResponse,
)
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.reports import REPORT_CATALOG

router = APIRouter(prefix="/api/v1", tags=["reports"])


@router.get("/reports/catalog", response_model=ReportCatalogResponse)
async def get_report_catalog(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> ReportCatalogResponse:
    del ctx
    return ReportCatalogResponse(
        reports=[
            ReportCatalogItem(
                key=item.key,
                title=item.title,
                description=item.description,
                columns=list(item.columns),
            )
            for item in REPORT_CATALOG
        ]
    )


@router.get("/reports/{report_key}", response_model=ReportResponse)
async def get_report(
    report_key: str,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReportResponse:
    return await build_report(session, ctx.tenant_id, report_key)


@router.get("/reports/{report_key}/csv")
async def export_report_csv(
    report_key: str,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    report = await build_report(session, ctx.tenant_id, report_key)
    csv_text = render_report_csv(report)
    await AuditRepository(session).record(
        event_type="report.exported",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "report_key": report_key,
            "format": "csv",
            "row_count": report.row_count,
        },
    )
    await session.commit()
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    filename = f"tradeshock-{report_key}-{stamp}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
        status_code=status.HTTP_200_OK,
    )
