# PROTOCOL ZERO

**Human Intent. Verified Action.**

PROTOCOL ZERO is a Gemini-powered Universal Intent-to-Action Intelligence Platform built around the **Evidence-to-Action Compiler (EAC)**. It transforms unstructured, multimodal real-world inputs (voice, images, PDFs, text) into evidence-backed, conflict-aware, human-authorized action proposals across societal domains.

## Core Invariant

> **Gemini proposes. Deterministic rules evaluate. Authorized humans decide.**

## Current Status (Day 1 Foundation)
- **Implemented:** Monorepo scaffold, Docker Compose (`postgres:16-alpine`, FastAPI backend, Next.js 16 frontend), SQLAlchemy 2.0 models + Alembic initial migration, secure evidence ingestion (magic-byte MIME, SHA-256, quarantine/validated storage), Domain Adapter Registry (`civic`, `disaster`, `healthcare`), `gemini-4-hydrogen` / `gemini-3.8-flash` multimodal extraction, backend provenance span validation, and live system-status frontend shell.
- **Deferred to Days 2–4:** Full verification rule engine, counterfactual 4-layer simulator, RBAC approval workflow, hash-chained audit UI, React Flow evidence graph, and expiring reference QR handoff.

## Quick Start

1. Copy `.env.example` to `.env` and ensure `GEMINI_API_KEY` is set in your environment.
2. Start the stack:
   ```bash
   docker compose up -d --build
   ```
3. Run Alembic migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. Access:
   - Frontend: `http://localhost:3000`
   - Backend OpenAPI Docs: `http://localhost:8000/docs`
   - Health Endpoint: `http://localhost:8000/api/v1/health`

## Running Tests

```bash
# Unit tests
docker compose exec backend pytest tests/unit

# Integration tests (requires live DB & GEMINI_API_KEY)
docker compose exec backend pytest -m integration
```
