# tenant-auth Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: Replaceable Identity Provider Abstraction
Authentication SHALL be defined behind a replaceable `IdentityProvider` port in `packages/domain`, with an MVP local email/password implementation that does not lock the codebase to a paid external identity provider.

#### Scenario: Local email/password authentication succeeds
- **WHEN** an active user submits valid email and password credentials to the login endpoint
- **THEN** the system verifies the password against its **Argon2id** hash, creates a server-side session storing only a hashed opaque token, issues a secure session cookie (`HttpOnly`, `SameSite`; `Secure` outside local HTTP dev), and returns non-sensitive user and tenant metadata

#### Scenario: Invalid credentials are rejected safely
- **WHEN** a user submits an unknown email or wrong password
- **THEN** the API returns HTTP `401` with a generic error message without disclosing whether the account exists or logging credentials

### Requirement: Secure Session and Short-Lived Credential Lifecycle
Sessions SHALL expire, support explicit revocation on logout, and never store raw session tokens in the database. Any issued access credentials SHALL be short-lived.

#### Scenario: Revoked or expired session cannot access protected routes
- **WHEN** a client sends a request using a logged-out (revoked) or expired session token
- **THEN** the API rejects the request with HTTP `401`

### Requirement: Tenant Isolation and Role-Based Authorization
Every protected request SHALL resolve its `tenant_id` and role strictly from validated server-side credentials and enforce RBAC before accessing tenant-scoped resources.

#### Scenario: Cross-tenant access attempt is denied
- **WHEN** an authenticated user from Tenant A requests or attempts to mutate a resource belonging to Tenant B (including via spoofed request parameters or headers)
- **THEN** the system denies access (`403` or `404` without leaking Tenant B data) and never trusts client-supplied tenant identifiers

#### Scenario: Insufficient role is denied
- **WHEN** an authenticated user without the required role attempts a restricted operation
- **THEN** the API returns HTTP `403` and records an audit event where appropriate

### Requirement: Authentication and Authorization Audit Trail
Security-relevant authentication and authorization events (login success/failure, logout, access denial) SHALL be written to `audit.audit_events` with correlation ID, actor metadata (excluding secrets/passwords), and timestamp.

#### Scenario: Login and logout produce audit records
- **WHEN** a user logs in and subsequently logs out
- **THEN** `audit.audit_events` contains corresponding records tied to the request correlation ID and containing no plaintext passwords or raw tokens

