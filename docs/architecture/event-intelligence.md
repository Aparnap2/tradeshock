# Event Intelligence (Connectors & Normalization)

Domain: `packages/domain/src/tradeshock_domain/{connectors,normalization}.py`.
Edge fetch: `apps/api/src/tradeshock_api/connectors.py`.

## Adapters
- **RSS/Atom**: bounded XML parse; DTD/entity declarations rejected (XXE guard); items capped at `limit` (max 100).
- **HTTP JSON**: list payloads or `{"events": [...]}`; generic field aliases (title/headline/name, body/description/...).
- **GDELT DOC 2.0**: `articles[]` with `seendate` parsing; body falls back to headline (GDELT provides no body).
- **Synthetic**: 5 deterministic templates labelled `Synthetic:` / `is_synthetic=true`; rotation advances per run so repeat syncs demonstrate dedup then new items.

## Fetch hardening
Every URL (initial and each redirect target, max 3) passes `validate_outbound_url`
(rejects private/loopback/link-local/metadata targets and embedded credentials).
Timeouts from settings, 2 MB response cap, ≤3 attempts with backoff only on
retryable statuses/network errors. Failures persist a `failed` connector run,
mark the source `degraded`, increment `consecutive_failures`, and audit — the
API never 500s on a bad feed.

## Normalization & dedup
`normalize_event` strips HTML/control/zero-width characters, collapses
whitespace, clamps reliability to [0,1], defaults unknown severity to `medium`,
validates category against the event taxonomy (else deterministic classifier),
detects language by script heuristic, and records extraction metadata
(char/word counts, reliability, published_at, adapter). Dedup is by content
fingerprint (`compute_event_fingerprint`) with a unique constraint race-safe
fallback that increments `duplicate_count`.

## Related events
`find_related_events` scores shared ports (+3), countries (+2), keywords (+1
each), same category (+1); similarity = min(1, score/8); results carry
transparent `shared_port:TWKHH`-style reasons. Tenant-scoped, self excluded.
