# Architecture (Day 1 Implemented)

## Overview
PROTOCOL ZERO uses a modular monolith backend (FastAPI + SQLAlchemy 2.0 + PostgreSQL 16) paired with a Next.js 16 TypeScript operations shell.

## Core Components Implemented in Day 1
1. **Ingestion (`app/core/ingestion/`, `app/core/storage/`):**
   - Validates file extensions, magic-byte signatures, declared vs. detected MIME types, file size caps (25 MB/file, 100 MB/incident), and PDF page caps (50 pages).
   - Computes SHA-256 over raw file bytes and stores media in `storage/quarantine` before promoting to `storage/validated` under UUID storage keys.
   - `LocalDevScannerService` explicitly records `skipped_local_dev` rather than claiming a clean scan.
2. **Domain Adapter Registry (`app/adapters/`):**
   - Separates declarative `DomainAdapterConfig` (Pydantic) from `DomainAdapterRuntime` (Python `Protocol`).
   - Registers `civic`, `disaster`, and `healthcare` adapters at startup.
3. **Gemini Extraction (`app/integrations/gemini/`):**
   - Uses `google-genai==3.7.0` with `models/gemini-4-hydrogen` (primary) and `models/gemini-3.8-flash` (fallback).
   - Wraps text/PDF extracted content in `<untrusted_evidence>` delimiters and enforces strict Pydantic structured outputs (`GeminiExtractionPayload`).
4. **Backend Provenance Validator (`app/core/provenance/`):**
   - Deterministically validates Gemini-proposed spans against actual stored asset metadata (audio duration, image dimensions, PDF page count & extracted page text offsets, text length).
   - Marks invalid spans `provenance_unresolved`.
