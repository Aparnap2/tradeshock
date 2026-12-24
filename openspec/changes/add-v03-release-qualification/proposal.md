# Change: Add v0.3 Release Qualification

## Why
TradeShock v0.3 (`feat/v03-real-world-intelligence`) is a verified development
release candidate with green automated gates, but several operational release
qualification items remained unproven: diagnosing the NAT64/SSRF block on
`api.gdeltproject.org`, consuming a real public feed without weakening SSRF
controls, adversarial DNS/SSRF testing, connection-pool saturation recovery,
accelerated multi-cycle scheduler soak testing, worker termination recovery,
security scanner execution, backup/restore failure handling, and an honest
release qualification report.

## What Changes
- Validate NAT64 (`64:ff9b::/96`) and IPv4-mapped IPv6 addresses by unwrapping
  their embedded IPv4 address in `validate_outbound_url` so public hosts on
  DNS64 networks work while private/loopback/metadata embeddings stay blocked.
- Add release-qualification tests covering adversarial SSRF/NAT64 vectors,
  real PG16 connection-pool pressure recovery, accelerated multi-cycle
  scheduler soak with injected crash recovery, and backup/restore corruption
  detection.
- Execute real public feed ingestion (GDELT + public RSS) without weakening
  SSRF guards and record an end-to-end scenario using the real external event.
- Record exact security-scanner availability/output and publish an honest
  release qualification report keeping `main` untouched until PR review.

## Impact
- No new product features; release qualification only.
- Affected capability: new `release-qualification` spec delta.
- Branch stays `feat/v03-real-world-intelligence` (`main` untouched).
