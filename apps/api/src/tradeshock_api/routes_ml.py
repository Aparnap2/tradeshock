"""v0.2 ML prediction routes with explicit synthetic validation labels."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.deps import get_auth_context, get_db_session, require_min_role
from tradeshock_api.services_ml import DELAY_MODEL_NAME, predict_with_model
from tradeshock_api.services_stockout import predict_stockout
from tradeshock_contracts.intelligence import (
    PredictionRequest,
    PredictionResponse,
    StockoutPredictionRequest,
    StockoutPredictionResponse,
)
from tradeshock_contracts.lifecycle import MLModelVersionResponse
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


def _model_version_response(row: MLModelVersionModel) -> MLModelVersionResponse:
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
        if model.model_name != DELAY_MODEL_NAME:
            raise ConflictError("Model version is not a supplier delay risk model.")
    else:
        model = (
            await session.execute(
                select(MLModelVersionModel)
                .where(
                    MLModelVersionModel.tenant_id == ctx.tenant_id,
                    MLModelVersionModel.model_name == DELAY_MODEL_NAME,
                    MLModelVersionModel.status == "promoted",
                )
                .order_by(MLModelVersionModel.promoted_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if model is None:
            raise ConflictError(
                "No promoted supplier delay model version available. Run the synthetic "
                "baseline and promote a model version before requesting predictions."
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


@router.post(
    "/ml/stockout/predict",
    response_model=StockoutPredictionResponse,
)
async def create_stockout_prediction(
    body: StockoutPredictionRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> StockoutPredictionResponse:
    response = await predict_stockout(session, ctx.tenant_id, body)
    await AuditRepository(session).record(
        event_type="ml.stockout_prediction_created",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "prediction_id": str(response.id),
            "sku_id": response.sku_id,
            "model_version_id": (
                str(response.model_version_id) if response.model_version_id else None
            ),
            "prediction_mode": response.prediction_mode,
            "validation_scope": response.validation_scope,
            "confidence": response.confidence,
        },
    )
    await session.commit()
    return response


@router.post(
    "/ml/stockout/evaluate",
    response_model=MLModelVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def evaluate_stockout_candidate(
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ADMIN))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MLModelVersionResponse:
    import sys
    from pathlib import Path

    repo_root = str(Path(__file__).resolve().parents[4])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from ml.stockout_eval import run_stockout_evaluation

    report = run_stockout_evaluation(owner_approved=False)
    version = f"{report['version']}-{str(uuid4())[:6]}"
    row = MLModelVersionModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        model_name=str(report["model_name"]),
        version=version,
        algorithm=str(report["algorithm"]),
        validation_scope=str(report["validation_scope"]),
        dataset_version=str(report["dataset_version"]),
        status="candidate",
        metrics=report,
        limitations=list(report["limitations"]),
    )
    session.add(row)
    await AuditRepository(session).record(
        event_type="ml.stockout_candidate_registered",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "model_name": row.model_name,
            "version": version,
            "validation_scope": row.validation_scope,
        },
    )
    await session.commit()
    return _model_version_response(row)
