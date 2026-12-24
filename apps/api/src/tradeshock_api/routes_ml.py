"""v0.2 ML prediction routes with explicit synthetic validation labels."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.deps import get_auth_context, get_db_session, require_min_role
from tradeshock_api.services_ml import predict_with_model
from tradeshock_contracts.intelligence import PredictionRequest, PredictionResponse
from tradeshock_database.lifecycle_models import MLModelVersionModel, MLPredictionModel
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.errors import ConflictError, NotFoundError

router = APIRouter(prefix="/api/v1", tags=["ml-predictions"])


def _prediction_response(row: MLPredictionModel) -> PredictionResponse:
    return PredictionResponse(
        id=row.id,
        model_version_id=row.model_version_id,
        model_name=row.model_name,
        model_version=row.model_version,
        target=row.target,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        predicted_probability=row.predicted_probability,
        risk_category=row.risk_category,
        features=dict(row.features),
        feature_version=row.feature_version,
        horizon_days=row.horizon_days,
        validation_scope=row.validation_scope,
        limitations=list(row.limitations),
        created_at=row.created_at,
    )


@router.post(
    "/predictions",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_prediction(
    body: PredictionRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PredictionResponse:
    model: MLModelVersionModel | None
    if body.model_id is not None:
        model = (
            await session.execute(
                select(MLModelVersionModel).where(
                    MLModelVersionModel.id == body.model_id,
                    MLModelVersionModel.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if model is None:
            raise NotFoundError("Model version not found.")
    else:
        model = (
            await session.execute(
                select(MLModelVersionModel)
                .where(
                    MLModelVersionModel.tenant_id == ctx.tenant_id,
                    MLModelVersionModel.status == "promoted",
                )
                .order_by(MLModelVersionModel.promoted_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if model is None:
            raise ConflictError(
                "No promoted model version available. Run the synthetic baseline and "
                "promote a model version before requesting predictions."
            )
    if model.status != "promoted":
        raise ConflictError("Model version must be promoted before predictions can use it.")

    response = predict_with_model(model, body)
    row = MLPredictionModel(
        id=response.id,
        tenant_id=ctx.tenant_id,
        model_version_id=response.model_version_id,
        model_name=response.model_name,
        model_version=response.model_version,
        target=response.target,
        entity_type=response.entity_type,
        entity_id=response.entity_id,
        predicted_probability=response.predicted_probability,
        risk_category=response.risk_category,
        features=dict(response.features),
        feature_version=response.feature_version,
        horizon_days=response.horizon_days,
        validation_scope=response.validation_scope,
        limitations=list(response.limitations),
        created_at=response.created_at,
    )
    session.add(row)
    await AuditRepository(session).record(
        event_type="ml.prediction_created",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "prediction_id": str(row.id),
            "model_version_id": str(model.id),
            "entity_type": row.entity_type,
            "risk_category": row.risk_category,
            "validation_scope": row.validation_scope,
        },
    )
    await session.commit()
    return _prediction_response(row)


@router.get("/predictions", response_model=list[PredictionResponse])
async def list_predictions(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[PredictionResponse]:
    rows = (
        (
            await session.execute(
                select(MLPredictionModel)
                .where(MLPredictionModel.tenant_id == ctx.tenant_id)
                .order_by(MLPredictionModel.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [_prediction_response(r) for r in rows]


@router.get("/predictions/{prediction_id}", response_model=PredictionResponse)
async def get_prediction(
    prediction_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PredictionResponse:
    row = (
        await session.execute(
            select(MLPredictionModel).where(
                MLPredictionModel.id == prediction_id,
                MLPredictionModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Prediction not found.")
    return _prediction_response(row)
