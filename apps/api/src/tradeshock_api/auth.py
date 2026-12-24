"""Local Argon2id authentication provider with hashed sessions and short-lived bearer tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.config import AppSettings
from tradeshock_database.models import MembershipModel, SessionModel, TenantModel, UserModel
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.auth import (
    AuthContext,
    AuthenticatedUser,
    Role,
    SessionTokenPair,
    TenantMembership,
)
from tradeshock_domain.errors import AuthenticationError, ConflictError
from tradeshock_domain.idempotency import compute_token_hash


def _as_utc(dt: datetime) -> datetime:
    """Normalize offset-naive datetimes (e.g., SQLite tests) to UTC."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class LocalAuthProvider:
    """MVP IdentityProvider implementation backed by PostgreSQL + Argon2id."""

    def __init__(self, session: AsyncSession, settings: AppSettings) -> None:
        self._session = session
        self._settings = settings
        self._hasher = PasswordHasher(
            time_cost=settings.argon2_time_cost,
            memory_cost=settings.argon2_memory_cost_kib,
            parallelism=settings.argon2_parallelism,
        )
        # Precomputed dummy hash prevents timing enumeration on unknown emails.
        self._dummy_hash = self._hasher.hash("tradeshock-dummy-timing-guard-password")

    def hash_password(self, password: str) -> str:
        """Hash a plaintext password using Argon2id."""
        return self._hasher.hash(password)

    def verify_password(self, password_hash: str, password: str) -> bool:
        """Verify a password against an Argon2id hash."""
        try:
            return self._hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return False

    def mint_access_token(
        self,
        *,
        user_id: UUID,
        tenant_id: UUID,
        session_id: UUID,
        role: Role,
        expires_at: datetime,
    ) -> str:
        """Create a compact HMAC-SHA256 signed short-lived access token."""
        payload = {
            "sub": str(user_id),
            "tid": str(tenant_id),
            "sid": str(session_id),
            "role": role.value,
            "exp": int(expires_at.timestamp()),
        }
        encoded = base64.urlsafe_b64encode(
            json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        ).rstrip(b"=")
        sig = hmac.new(
            self._settings.session_secret.get_secret_value().encode("utf-8"),
            encoded,
            hashlib.sha256,
        ).digest()
        encoded_sig = base64.urlsafe_b64encode(sig).rstrip(b"=")
        return f"{encoded.decode('ascii')}.{encoded_sig.decode('ascii')}"

    def _verify_access_token(self, token: str) -> dict[str, object]:
        parts = token.split(".")
        if len(parts) != 2:
            raise AuthenticationError("Invalid access token.")
        encoded_b, sig_b = parts[0].encode("ascii"), parts[1]
        expected_sig = (
            base64.urlsafe_b64encode(
                hmac.new(
                    self._settings.session_secret.get_secret_value().encode("utf-8"),
                    encoded_b,
                    hashlib.sha256,
                ).digest()
            )
            .rstrip(b"=")
            .decode("ascii")
        )
        if not hmac.compare_digest(sig_b, expected_sig):
            raise AuthenticationError("Invalid access token.")
        padded = encoded_b + b"=" * (-len(encoded_b) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        except ValueError as exc:
            raise AuthenticationError("Invalid access token.") from exc
        if not isinstance(payload, dict):
            raise AuthenticationError("Invalid access token.")
        exp = payload.get("exp")
        if not isinstance(exp, int) or datetime.now(UTC).timestamp() >= exp:
            raise AuthenticationError("Access token expired.")
        return payload

    async def register_tenant_owner(
        self,
        *,
        tenant_name: str,
        tenant_slug: str,
        email: str,
        display_name: str,
        password: str,
        correlation_id: str,
        ip_address: str | None = None,
    ) -> SessionTokenPair:
        """Create a new tenant, owner user, membership, audit record, and session."""
        normalized_email = email.strip().lower()
        tenant = TenantModel(id=uuid4(), name=tenant_name.strip(), slug=tenant_slug.strip().lower())
        user = UserModel(
            id=uuid4(),
            email=normalized_email,
            display_name=display_name.strip(),
            password_hash=self.hash_password(password),
        )
        membership = MembershipModel(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=Role.OWNER.value,
        )
        self._session.add_all([tenant, user])
        try:
            await self._session.flush()
            self._session.add(membership)
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError("Tenant slug or email is already registered.") from exc

        pair = await self._issue_session(
            user=user,
            tenant=tenant,
            role=Role.OWNER,
            ip_address=ip_address,
        )
        audit = AuditRepository(self._session)
        await audit.record(
            event_type="auth.tenant_registered",
            outcome="success",
            correlation_id=correlation_id,
            tenant_id=tenant.id,
            actor_user_id=user.id,
            metadata={"role": Role.OWNER.value},
        )
        await self._session.commit()
        return pair

    async def authenticate_password(
        self,
        *,
        email: str,
        password: str,
        correlation_id: str,
        ip_address: str | None = None,
    ) -> SessionTokenPair:
        """Verify email/password with Argon2id and create a server-side session."""
        normalized_email = email.strip().lower()
        stmt = select(UserModel).where(UserModel.email == normalized_email)
        user = (await self._session.execute(stmt)).scalar_one_or_none()
        audit = AuditRepository(self._session)

        if user is None:
            self.verify_password(self._dummy_hash, password)
            await audit.record(
                event_type="auth.login",
                outcome="failure",
                correlation_id=correlation_id,
                actor_user_id=None,
                metadata={"reason": "invalid_credentials"},
            )
            await self._session.commit()
            raise AuthenticationError("Invalid email or password.")

        if not user.is_active or not self.verify_password(user.password_hash, password):
            await audit.record(
                event_type="auth.login",
                outcome="failure",
                correlation_id=correlation_id,
                actor_user_id=user.id,
                metadata={"reason": "invalid_credentials"},
            )
            await self._session.commit()
            raise AuthenticationError("Invalid email or password.")

        m_stmt = (
            select(MembershipModel, TenantModel)
            .join(TenantModel, TenantModel.id == MembershipModel.tenant_id)
            .where(MembershipModel.user_id == user.id, TenantModel.is_active.is_(True))
            .order_by(MembershipModel.created_at.asc())
            .limit(1)
        )
        row = (await self._session.execute(m_stmt)).first()
        if row is None:
            await audit.record(
                event_type="auth.login",
                outcome="failure",
                correlation_id=correlation_id,
                actor_user_id=user.id,
                metadata={"reason": "no_active_membership"},
            )
            await self._session.commit()
            raise AuthenticationError("Invalid email or password.")

        membership, tenant = row[0], row[1]
        role = Role(membership.role)
        pair = await self._issue_session(
            user=user,
            tenant=tenant,
            role=role,
            ip_address=ip_address,
        )
        await audit.record(
            event_type="auth.login",
            outcome="success",
            correlation_id=correlation_id,
            tenant_id=tenant.id,
            actor_user_id=user.id,
            metadata={"session_id": str(pair.session_id), "role": role.value},
        )
        await self._session.commit()
        return pair

    async def resolve_session(
        self,
        *,
        session_token: str,
        correlation_id: str,
    ) -> AuthContext:
        """Resolve an opaque session token to an immutable AuthContext."""
        token_hash = compute_token_hash(session_token)
        stmt = (
            select(SessionModel, UserModel, TenantModel, MembershipModel)
            .join(UserModel, UserModel.id == SessionModel.user_id)
            .join(TenantModel, TenantModel.id == SessionModel.tenant_id)
            .join(
                MembershipModel,
                (MembershipModel.tenant_id == SessionModel.tenant_id)
                & (MembershipModel.user_id == SessionModel.user_id),
            )
            .where(SessionModel.token_hash == token_hash)
        )
        row = (await self._session.execute(stmt)).first()
        if row is None:
            raise AuthenticationError("Session not found or invalid.")
        sess, user, tenant, membership = row[0], row[1], row[2], row[3]
        if sess.revoked_at is not None or _as_utc(sess.expires_at) <= datetime.now(UTC):
            raise AuthenticationError("Session expired or revoked.")
        if not user.is_active or not tenant.is_active:
            raise AuthenticationError("Account or tenant is inactive.")

        return AuthContext(
            user_id=user.id,
            email=user.email,
            tenant_id=tenant.id,
            tenant_name=tenant.name,
            role=Role(membership.role),
            session_id=sess.id,
            correlation_id=correlation_id,
            display_name=user.display_name,
        )

    async def resolve_access_token(
        self,
        *,
        access_token: str,
        correlation_id: str,
    ) -> AuthContext:
        """Verify HMAC signature/expiry and confirm the backing session is active."""
        payload = self._verify_access_token(access_token)
        try:
            session_id = UUID(str(payload["sid"]))
            user_id = UUID(str(payload["sub"]))
            tenant_id = UUID(str(payload["tid"]))
        except (KeyError, ValueError) as exc:
            raise AuthenticationError("Invalid access token claims.") from exc

        stmt = (
            select(SessionModel, UserModel, TenantModel, MembershipModel)
            .join(UserModel, UserModel.id == SessionModel.user_id)
            .join(TenantModel, TenantModel.id == SessionModel.tenant_id)
            .join(
                MembershipModel,
                (MembershipModel.tenant_id == SessionModel.tenant_id)
                & (MembershipModel.user_id == SessionModel.user_id),
            )
            .where(
                SessionModel.id == session_id,
                SessionModel.user_id == user_id,
                SessionModel.tenant_id == tenant_id,
            )
        )
        row = (await self._session.execute(stmt)).first()
        if row is None:
            raise AuthenticationError("Session not found or invalid.")
        sess, user, tenant, membership = row[0], row[1], row[2], row[3]
        if sess.revoked_at is not None or _as_utc(sess.expires_at) <= datetime.now(UTC):
            raise AuthenticationError("Session expired or revoked.")
        if not user.is_active or not tenant.is_active:
            raise AuthenticationError("Account or tenant is inactive.")

        return AuthContext(
            user_id=user.id,
            email=user.email,
            tenant_id=tenant.id,
            tenant_name=tenant.name,
            role=Role(membership.role),
            session_id=sess.id,
            correlation_id=correlation_id,
            display_name=user.display_name,
        )

    async def revoke_session(
        self,
        *,
        session_id: UUID,
        tenant_id: UUID,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> None:
        """Revoke an active session within the caller's tenant and emit an audit event."""
        stmt = select(SessionModel).where(
            SessionModel.id == session_id,
            SessionModel.tenant_id == tenant_id,
        )
        sess = (await self._session.execute(stmt)).scalar_one_or_none()
        if sess is not None and sess.revoked_at is None:
            sess.revoked_at = datetime.now(UTC)
            await self._session.flush()

        audit = AuditRepository(self._session)
        await audit.record(
            event_type="auth.logout",
            outcome="success",
            correlation_id=correlation_id,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            metadata={"session_id": str(session_id)},
        )
        await self._session.commit()

    async def _issue_session(
        self,
        *,
        user: UserModel,
        tenant: TenantModel,
        role: Role,
        ip_address: str | None,
    ) -> SessionTokenPair:
        now = datetime.now(UTC)
        raw_session_token = secrets.token_urlsafe(32)
        session_expires_at = now + timedelta(seconds=self._settings.session_ttl_seconds)
        access_expires_at = now + timedelta(seconds=self._settings.access_token_ttl_seconds)
        sess = SessionModel(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            token_hash=compute_token_hash(raw_session_token),
            ip_address=ip_address,
            expires_at=session_expires_at,
        )
        self._session.add(sess)
        await self._session.flush()

        access_token = self.mint_access_token(
            user_id=user.id,
            tenant_id=tenant.id,
            session_id=sess.id,
            role=role,
            expires_at=access_expires_at,
        )
        auth_user = AuthenticatedUser(
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
            membership=TenantMembership(tenant_id=tenant.id, tenant_name=tenant.name, role=role),
        )
        return SessionTokenPair(
            session_id=sess.id,
            session_token=raw_session_token,
            session_expires_at=session_expires_at,
            access_token=access_token,
            access_expires_at=access_expires_at,
            user=auth_user,
        )
