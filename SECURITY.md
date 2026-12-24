# Security Policy

## Reporting a Vulnerability
If you discover a security vulnerability in TradeShock, **please do not open a public issue**. Report it privately via GitHub Security Advisories on [github.com/Aparnap2/tradeshock](https://github.com/Aparnap2/tradeshock/security/advisories) with reproduction steps and impact details.

## Core Security Guarantees in v0.1.0
- **Tenant Isolation:** Server-side `AuthContext` resolved from validated sessions/tokens; client-supplied tenant headers are never trusted as authority.
- **Password & Session Hygiene:** Argon2id hashing (`argon2-cffi`), SHA-256 hashed opaque session tokens, `HttpOnly`/`SameSite=Lax` cookies (`Secure` enforced in production).
- **External Policy Engine:** Consequential actions require human approval bound to a SHA-256 payload hash with expiry; forbidden autonomous actions (`execute_payment`, `autonomous_purchase`, `autonomous_supplier_switch`) are hard-blocked outside any LLM.
- **Prompt-Injection & SSRF Guards:** External event text is screened, redacted, and fenced as untrusted data; outbound source URLs block metadata, private, loopback, and link-local targets.
- **Auditability:** Security-relevant events log to `audit.audit_events` with `correlation_id` and secret scrubbing.

See [docs/security/threat-model.md](docs/security/threat-model.md) for full details.
