# ADR-0004: Replaceable Authentication Abstraction

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
MVP needs secure multi-tenant authentication without locking into a paid identity provider.

## Decision
- Define an `IdentityProvider` protocol in `packages/domain`.
- Implement `LocalAuthProvider` for MVP: email/password with **Argon2id** hashing (`argon2-cffi`), opaque session tokens stored **hashed** in PostgreSQL, expiry, explicit revocation, `HttpOnly`/`SameSite` cookies (`Secure` outside local HTTP dev), short-lived HMAC-signed access tokens for API clients where applicable, RBAC, and strict server-side tenant resolution.
- Record auth/admin/denial events in `audit.audit_events` without secrets.

## Consequences
- Zero paid IdP dependency in MVP while keeping OIDC/enterprise IdP integration replaceable behind a clean port.
