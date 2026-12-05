# PROTOCOL ZERO

**Human Intent. Verified Action.**

**PROTOCOL ZERO** is a Gemini-powered **Universal Intent-to-Action Intelligence Platform** built around a domain-independent **Evidence-to-Action Compiler (EAC)**. It bridges messy, unstructured real-world human inputs (mixed-language voice notes, photographs, PDFs, and text reports) and complex institutional workflows by transforming raw evidence into source-linked, deterministically verified, human-authorized actions.

> **Core Architectural Invariant:**  
> **Gemini proposes. Deterministic rules evaluate. Authorized humans decide.**

---

## Hackathon Context

Built solo for the **PromptWars 2026** AI innovation hackathons on Hack2skill, turning real-world societal challenges into working, verified AI systems under tight submission timelines:

- **PromptWars x Hoollow 1.0** (*Virtual · Nov 21 – Dec 14, 2026*) — Societal Benefit Track: universal bridge between messy human intent and complex institutional systems.
- **PromptWars x UDTech India 2026** (*Virtual · Dec 5 – Dec 6, 2026 · Open Innovation*) — Generative AI & prompt engineering challenge focused on creative, original real-world problem solving (*Think. Prompt. Build. Innovate.*).
- **Builder:** Shivang Saxena (`shivangsaxena1011`)

---

## Why PROTOCOL ZERO

Citizens, field volunteers, and families in crisis do not communicate in clean database schemas—they send voice recordings, blurry photos, scanned prescriptions, and fragmented messages. Generic chatbots summarize text or hallucinate certainty. **PROTOCOL ZERO** enforces strict epistemic separation:

1. **Multimodal Extraction (`models/gemini-4-hydrogen` & `models/gemini-3.8-flash`):** Extracts atomic claims from untrusted text, audio, images, and PDFs wrapped in prompt-injection boundaries, proposing grounded source spans (`char_start`/`char_end`, PDF pages, bounding boxes, audio timestamps) without ever declaring truth.
2. **Deterministic Verification Engine (`RULE-PROV-01` – `RULE-GATE-01`):**
   - **Provenance & Integrity:** Blocks claims with unresolved source spans or quarantined/corrupted assets.
   - **Conflict Preservation:** Detects contradictory claims and preserves *both* sides for human resolution—never silently picking a winner.
   - **Authority- & Nature-Aware Temporal Reasoning:** Supersedes stale `transient` telemetry while protecting `persistent` facts from silent overwrite.
   - **Missing-Information Detection:** Surfaces domain-specific `InformationGap`s and lets operators resolve them with source-linked evidence.
   - **Safety & Clinical Review Triggers:** Flags high-risk hazards (e.g., Penicillin allergy + Amoxicillin prescription cross-reactivity) for qualified human review without autonomously diagnosing or prescribing.
3. **4-Layer Counterfactual Crisis Simulator:** Runs isolated *"what-if"* assumptions on deep-copied in-memory snapshots (`Verified Facts` -> `Hypothetical Assumptions` -> `Rule-Derived Results` -> `Action Eligibility Delta`) with zero mutation to persisted evidence, claims, or approval state.
4. **Human-Authorized Action Center & Signed QR Handoff:** Role-based gating (`citizen`, `analyst`, `responder`, `clinician_reviewer` in development simulation mode) plus HMAC-SHA256 signed, short-lived, one-time redeemable QR handoff tokens (`jti`, `exp`, `scope="handoff:read"`).
5. **Tamper-Evident Audit Chain:** Append-only, transaction-serialized (`SELECT ... FOR UPDATE`) SHA-256 hash-chained `AuditEvent` log with automatic secret/PHI redaction and cryptographic chain verification.

---

## Domain Adapters

One shared EAC engine powers three operational domains out of the box:

| Domain | Adapter Output | Key Domain Rules |
| :--- | :--- | :--- |
| **Civic Infrastructure** (`civic`) | `municipal_work_order` | Missing location/asset gaps, electrical/gas/collapse safety triggers, transient pressure supersession |
| **Disaster Response** (`disaster`) | `disaster_coordination_brief` | Contradictory route status preservation, 6h transient shelter TTL, trapped-civilian safety triggers |
| **Healthcare Handoff** (`healthcare`) | `clinical_sbar_handoff` | Penicillin/beta-lactam cross-reactivity safety gate (`RULE-SAFE-01`), mandatory clinician review, citizen PII redaction |

---

## Architecture & Tech Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0, PostgreSQL 16, Alembic, Pydantic v2, `google-genai`
- **Frontend:** Next.js 16 (App Router, Turbopack), TypeScript, Tailwind CSS, `@xyflow/react` (interactive Evidence Graph), `qrcode.react`
- **Infrastructure:** Multi-container Docker Compose (`db`, `backend`, `frontend`) with health checks and non-root execution

### Key Operations Views
- **Operations Overview (`/`):** Live database metrics, synthetic scenario launcher (Civic, Disaster, Healthcare), and transparent external integration status.
- **Incident Intake (`/incidents/new`):** Mobile-first multi-file and text evidence submission with SHA-256 hashing.
- **4-Pane Intelligence Workspace (`/incidents/[id]`):** Raw Evidence Locker, Claims & Timeline, Deterministic Verification & Gap Resolution, and Action Center + QR Handoff.
- **Evidence Graph (`/incidents/[id]/graph`):** Interactive lineage graph (`EvidenceAsset -> Claim -> Verification -> ActionProposal`).
- **Scenario Simulator (`/incidents/[id]/simulator`):** Isolated 4-layer counterfactual evaluation.
- **Audit History (`/incidents/[id]/audit`):** Cryptographic SHA-256 hash-chain inspector.

---

## Quality, Security & Accessibility Standards

- **Static Analysis & Typing:** Strict `mypy` type checking across all backend source files, `ruff` lint compliance, and ESLint + Next.js production TypeScript build verification.
- **Security Controls:** Magic-byte MIME verification, path-traversal prevention, untrusted-evidence prompt isolation, HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), explicit CORS allowlists, RBAC enforcement, and automatic audit payload redaction.
- **Accessibility:** Semantic HTML landmarks, keyboard skip-to-content navigation, `aria-label` / `htmlFor` form associations, `aria-live` status announcements, `role="dialog"` with `Escape` key dismissal, and scoped data-table headers.
- **Honest Scope & Synthetic Boundaries:** Development-mode role switching is explicitly labeled (`DEV AUTH SIMULATION`), and external agency APIs (`municipal_311_api`, `hospital_ehr_fhir`, `emergency_cad_dispatch`) are clearly marked as disconnected synthetic handoff targets rather than fabricated live integrations.

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Data Model](docs/DATA_MODEL.md)
- [API Reference](docs/API.md)
- [Security Architecture](docs/SECURITY.md)
- [Implementation Report](docs/IMPLEMENTATION_REPORT.md)
