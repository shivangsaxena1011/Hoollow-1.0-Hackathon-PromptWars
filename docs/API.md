# API Specification (Day 1)

Base path: `/api/v1`

- `GET /api/v1/health` — Returns API status, DB connectivity, registered domains, and Gemini configuration status.
- `GET /api/v1/health/database` — Returns PostgreSQL connectivity (`SELECT 1`).
- `POST /api/v1/incidents` — Creates an incident after validating `domain_id` against `DomainAdapterRegistry`.
- `GET /api/v1/incidents` — Lists incidents ordered by `created_at DESC`.
- `GET /api/v1/incidents/{incident_id}` — Fetches a single incident.
- `POST /api/v1/evidence/upload` — Multipart upload (`incident_id`, optional `captured_at`, `file`) with security validation, quarantine/validated promotion, SHA-256, and metadata extraction.
- `GET /api/v1/evidence/{evidence_id}` — Fetches evidence asset metadata.
- `POST /api/v1/extract` — Runs Gemini multimodal extraction for `{incident_id, asset_id}` and persists provenance-validated `Claim` and `ClaimSource` rows.
