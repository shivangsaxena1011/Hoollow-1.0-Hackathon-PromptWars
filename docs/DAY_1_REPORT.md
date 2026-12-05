# PROTOCOL ZERO — Day 1 Completion Report

## 1. Environment Findings
- **OS:** Windows 11
- **Host Runtimes:** `node v26.13.1`, `npm 11.20.0`, `python 3.14.10`, `uv 0.11.25`, `docker 29.9.3` (Linux containers), `git 2.56.1`
- **Secret Status:** `GEMINI_API_KEY` is set in environment (never printed or committed).
- **Host Compatibility Findings:**
  1. Port `5432` on `127.0.0.1` is occupied by an existing container (`shenova-postgres-1`). Docker Compose exposes PostgreSQL on host port `127.0.0.1:5433:5432` while internal container networking uses `db:5432`.
  2. Windows Application Control policy blocks `.pyd` Cython extensions in host `uv` cache (`_collections_cy`). Backend Python 3.13 (`python:3.13-slim`) runs cleanly inside Docker, and `uv.lock` pins all 65 resolved packages including `google-genai==3.7.0`.

## 2. Database & Migration Status
- **Database:** `postgres:16-alpine` (`protocol-zero-db`) healthy.
- **Models Created:** `Incident`, `EvidenceAsset`, `Claim`, `ClaimSource` (`app/models/`).
- **Migration:** `20261206_0001 (head)` applied cleanly via `alembic upgrade head`.

## 3. Upload Security & Provenance
- **Ingestion (`app/core/ingestion/`):** Magic-byte MIME detection, executable signature blocking (`MZ`, `ELF`, `#!`, Mach-O), declared/detected MIME verification, 25 MB/file & 100 MB/incident caps, 50-page PDF cap, 500k-char decompression cap, SHA-256 over raw bytes, UUID storage keys, `quarantine` -> `validated` promotion, and honest `skipped_local_dev` scan status.
- **Provenance (`app/core/provenance/validator.py`):** Deterministic bounds validation for audio duration, image dimensions, PDF page count & extracted page text offsets, and plain-text offsets. Invalid spans are marked `provenance_unresolved`.

## 4. Domain Adapter Registry
- Separates `DomainAdapterConfig` (Pydantic) from `DomainAdapterRuntime` (Python `Protocol`).
- Registered at startup: `civic`, `disaster`, `healthcare`.

## 5. Gemini Integration & Live Modality Results
- **Models:** `models/gemini-4-hydrogen` (primary) and `models/gemini-3.8-flash` (fallback), `google-genai==3.7.0`.
- **Live Modality Integration Tests (`pytest -m integration`):**
  - Text (`test_gemini_text_extraction_live`): **PASSED**
  - Image (`test_gemini_image_extraction_live`): **PASSED**
  - Audio (`test_gemini_audio_extraction_live`): **PASSED**
  - PDF (`test_gemini_pdf_extraction_live`): **PASSED** (passed on isolated retry after a transient `RemoteProtocolError` / `ConnectError` at the end of the 4-minute combined run)

## 6. Automated Verification Results
- **Unit Tests (`pytest tests/unit -v`):** **26 passed, 0 failed, 0 skipped**
- **Database Integration (`test_database_tables_and_relationships`):** **PASSED**
- **Type Check (`mypy app`):** **Success: no issues found in 55 source files**
- **Frontend (`next build` + TypeScript):** **Compiled & built cleanly** (`http://127.0.0.1:3000` returns HTTP 200)
- **Backend Health (`http://127.0.0.1:8000/api/v1/health`):** `status: "ok"`, `database_connected: true`, `gemini_configured: true`, `registered_domains: ["civic", "disaster", "healthcare"]`

## 7. Exact Commands to Start & Verify
```bash
docker compose up -d
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend pytest tests/unit -v
docker compose exec -T backend pytest -m integration -v
```
