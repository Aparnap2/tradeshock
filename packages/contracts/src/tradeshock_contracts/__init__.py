"""Shared Pydantic v2 contracts and startup configuration."""

from tradeshock_contracts.api import (
    AuthSessionResponse,
    ErrorResponse,
    HealthComponent,
    HealthResponse,
    LoginRequest,
    RegisterTenantRequest,
    RoleSummary,
    UsageRecordInput,
    UserResponse,
)
from tradeshock_contracts.config import AppSettings, Environment, load_settings

__all__ = [
    "AppSettings",
    "AuthSessionResponse",
    "Environment",
    "ErrorResponse",
    "HealthComponent",
    "HealthResponse",
    "LoginRequest",
    "RegisterTenantRequest",
    "RoleSummary",
    "UsageRecordInput",
    "UserResponse",
    "load_settings",
]
