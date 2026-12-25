# Tasks — v0.3 Release Qualification

- [x] Diagnose `api.gdeltproject.org` DNS/SSRF anomaly (NAT64 `64:ff9b::/96` RFC 6052 false positive)
- [x] Harden `validate_outbound_url` to unwrap NAT64 & IPv4-mapped IPv6 and verify adversarial SSRF tests
- [x] Consume real public feed(s) (GDELT / public RSS) through SSRF-guarded connector & run end-to-end scenario
- [x] Run accelerated multi-cycle scheduler soak with injected crash recovery & PG16 pool exhaustion test
- [x] Run backup/restore failure-handling test (corrupted archive fails cleanly)
- [x] Run available security scanners (Bandit / pip-audit / pnpm audit; record Trivy/Semgrep/Gitleaks honestly)
- [x] Publish `docs/project-execution/v03-release-qualification-report.md` and validate `openspec validate --strict --all`
