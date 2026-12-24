# TradeShock Security Baseline (Phase 0)

## Governing Controls
- **Authentication:** Email/password with **Argon2id** hashing (`argon2-cffi`). Sessions store SHA-256 hashes of opaque random tokens—never plaintext tokens. Cookies use `HttpOnly`, `SameSite=Lax`, and `Secure` outside local HTTP dev.
- **Tenant isolation:** Every protected request derives `AuthContext(user_id, tenant_id, role, session_id, correlation_id)` strictly from validated server-side credentials. Client-supplied tenant identifiers are never trusted as authority. Repositories require explicit `tenant_id` scoping.
- **RBAC baseline:**
  | Role | Read Tenant Data | Manage Users/Settings | Approve Actions (future) |
  | --- | --- | --- | --- |
  | `owner` | Yes | Yes | Yes |
  | `admin` | Yes | Yes | Yes |
  | `analyst` | Yes | No | No |
  | `viewer` | Yes (read-only) | No | No |
- **Audit trail:** Login success/failure, logout, access denial, and future consequential actions log to `audit.audit_events` with `correlation_id` and no secrets.
- **Secret hygiene:** No committed secrets. Startup configuration validates required settings and fails fast without printing secret values. Structured logs scrub sensitive fields (`password`, `token`, `secret`, `authorization`, `api_key`).
- **Agent & external-content safety:** External content is untrusted. LLMs never execute arbitrary shell commands, mutate databases directly, or perform authoritative financial arithmetic.
- **Containers:** API and worker Dockerfiles run as non-root UIDs with pinned base image tags and zero baked secrets.
