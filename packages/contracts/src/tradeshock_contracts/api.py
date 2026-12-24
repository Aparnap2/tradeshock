"""Shared Pydantic v2 API request and response schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StrictModel(BaseModel):
    """Base contract enforcing strict extra-field rejection."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ErrorResponse(StrictModel):
    """Consistent structured error envelope."""

    error_code: str
    message: str
    correlation_id: str


class HealthComponent(StrictModel):
    """Single dependency health status."""

    name: str
    status: Literal["healthy", "unhealthy"]
    latency_ms: float | None = None
    detail: str | None = None


class HealthResponse(StrictModel):
    """Health/readiness response envelope."""

    status: Literal["ok", "degraded", "unavailable"]
    service: str
    environment: str
    components: list[HealthComponent] = Field(default_factory=list)


class LoginRequest(StrictModel):
    """Email/password authentication request."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RegisterTenantRequest(StrictModel):
    """Bootstrap a new tenant with an initial owner account."""

    tenant_name: str = Field(min_length=2, max_length=120)
    tenant_slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=12, max_length=256)


class UserResponse(StrictModel):
    """Non-sensitive authenticated user metadata."""

    user_id: UUID
    email: str
    display_name: str
    tenant_id: UUID
    tenant_name: str
    role: Literal["owner", "admin", "analyst", "viewer"]


class AuthSessionResponse(StrictModel):
    """Response returned on successful login or tenant registration."""

    user: UserResponse
    access_token: str
    access_expires_at: datetime
    session_expires_at: datetime


class RoleSummary(StrictModel):
    """Simple admin-only endpoint payload demonstrating RBAC."""

    tenant_id: UUID
    role: str
    message: str


class UsageRecordInput(StrictModel):
    """Non-float usage/cost accounting record emitted for model calls."""

    tenant_id: UUID | None = None
    correlation_id: str = Field(min_length=1, max_length=128)
    provider: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=128)
    operation: str = Field(min_length=1, max_length=64)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    estimated_cost_usd: Decimal = Field(ge=Decimal("0"))
    latency_ms: int = Field(ge=0)
    status: Literal["succeeded", "failed", "budget_exceeded"] = "succeeded"
