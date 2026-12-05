# Data Model (Day 1)

Managed via SQLAlchemy 2.0 and Alembic (`app/migrations/versions/20261206_0001_initial_schema.py`).

## Entities
- **`incidents`**: `id` (UUID), `domain_id`, `title`, `description`, `status`, `is_synthetic_demo`, `created_at`, `updated_at`.
- **`evidence_assets`**: `id` (UUID), `incident_id` (FK -> `incidents.id` CASCADE), `original_filename`, `storage_key` (unique), `sha256`, `declared_mime_type`, `detected_mime_type`, `byte_size`, `captured_at`, `uploaded_at`, `integrity_status`, `scan_status`, `processing_status`, `extracted_text_cache` (JSONB), `media_duration_sec`, `image_width`, `image_height`, `page_count`, `created_at`.
- **`claims`**: `id` (UUID), `incident_id` (FK -> `incidents.id` CASCADE), `subject`, `predicate`, `value` (JSONB), `claim_type`, `claim_nature`, `provenance_status`, `verification_status`, `model_confidence`, `extraction_model`, `extraction_model_version`, `prompt_version`, `extraction_request_id`, `extracted_at`, `event_time`, `observed_at`, `created_at`.
- **`claim_sources`**: `id` (UUID), `claim_id` (FK -> `claims.id` CASCADE), `asset_id` (FK -> `evidence_assets.id` CASCADE), `source_location` (JSONB), `excerpt`, `provenance_validation_status`, `created_at`.
