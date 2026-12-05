from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.base import DomainAdapterRuntime


@dataclass(frozen=True)
class AssetSnapshot:
    """Immutable snapshot of an uploaded evidence asset for rule evaluation."""

    id: str
    original_filename: str
    integrity_status: str
    scan_status: str
    processing_status: str
    captured_at: datetime | None = None


@dataclass
class ClaimSnapshot:
    """Snapshot of an extracted claim evaluated by deterministic rules."""

    id: str
    subject: str
    predicate: str
    value: Any
    claim_type: str
    claim_nature: str
    provenance_status: str
    verification_status: str
    extracted_at: datetime
    event_time: datetime | None = None
    observed_at: datetime | None = None
    model_confidence: float | None = None
    authority_rank: int = 1
    is_hypothetical: bool = False


@dataclass(frozen=True)
class DuplicateCandidate:
    """Potential duplicate incident surfaced during intake or verification."""

    incident_id: str
    title: str
    domain_id: str
    similarity_reason: str


@dataclass(frozen=True)
class VerificationResult:
    """Result emitted by a single deterministic verification rule."""

    rule_id: str
    rule_version: str
    status: str  # pass | warning | safety_concern | conflict | blocked
    explanation: str
    affected_claim_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class GapResult:
    """Domain-required information field status."""

    field_key: str
    subject: str
    predicate: str
    severity: str  # critical | recommended
    prompt_question: str
    resolved: bool
    resolved_by_claim_id: str | None = None


@dataclass(frozen=True)
class RelationResult:
    """Deterministic lineage edge between two claims."""

    from_claim_id: str
    to_claim_id: str
    relation_type: str  # contradicts | supports | supersedes | related_to
    origin: str = "deterministic_rule"


@dataclass
class EvaluationResult:
    """Complete deterministic verification output for an incident."""

    verifications: list[VerificationResult]
    gaps: list[GapResult]
    relations: list[RelationResult]
    claim_statuses: dict[str, str]
    gate_status: str  # blocked | ready_for_approval
    blocking_reasons: list[str]


def _normalize_value(value: Any) -> str:
    if isinstance(value, dict):
        if "text" in value:
            return str(value["text"]).strip().lower()
        return "|".join(f"{k}:{_normalize_value(v)}" for k, v in sorted(value.items()))
    if isinstance(value, list):
        return ",".join(_normalize_value(v) for v in value)
    return str(value).strip().lower()


def _effective_time(claim: ClaimSnapshot) -> datetime:
    dt = claim.event_time or claim.observed_at or claim.extracted_at
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _authority_rank(claim: ClaimSnapshot) -> int:
    if isinstance(claim.value, dict):
        source_auth = str(claim.value.get("authority", "")).lower()
        if source_auth in {"clinician", "official", "responder", "inspector", "authority"}:
            return 3
        if source_auth in {"document", "lab_report", "prescription", "sensor"}:
            return 2
    return max(claim.authority_rank, 1)


def _group_claims_by_key(
    claims: list[ClaimSnapshot],
) -> dict[tuple[str, str], list[ClaimSnapshot]]:
    by_key: dict[tuple[str, str], list[ClaimSnapshot]] = {}
    for c in claims:
        key = (c.subject.strip().lower(), c.predicate.strip().lower())
        by_key.setdefault(key, []).append(c)
    return by_key


def _evaluate_provenance(
    assets: list[AssetSnapshot],
    claims: list[ClaimSnapshot],
    claim_statuses: dict[str, str],
) -> VerificationResult:
    """RULE-PROV-01: Verify asset integrity and claim source-span provenance."""
    bad_assets = [
        a for a in assets
        if a.integrity_status != "valid" or a.processing_status in {"quarantined", "failed"}
    ]
    unresolved_claims = [
        c for c in claims if c.provenance_status not in {"resolved", "verified_span"}
    ]
    if not bad_assets and not unresolved_claims:
        return VerificationResult(
            rule_id="RULE-PROV-01",
            rule_version="1.0",
            status="pass",
            explanation="All assets passed integrity checks and all claims have verified spans.",
            affected_claim_ids=[],
        )

    for c in unresolved_claims:
        claim_statuses[c.id] = "unverified"
    return VerificationResult(
        rule_id="RULE-PROV-01",
        rule_version="1.0",
        status="blocked",
        explanation=(
            f"{len(bad_assets)} asset(s) failed integrity/quarantine and "
            f"{len(unresolved_claims)} claim(s) lack verified source provenance."
        ),
        affected_claim_ids=[c.id for c in unresolved_claims],
    )


def _evaluate_temporal_rules(
    adapter: DomainAdapterRuntime,
    claims: list[ClaimSnapshot],
    by_key: dict[tuple[str, str], list[ClaimSnapshot]],
    claim_statuses: dict[str, str],
    relations: list[RelationResult],
    now: datetime,
) -> tuple[VerificationResult, set[str]]:
    """RULE-TEMP-01: Apply authority- and nature-aware supersession and TTL checks."""
    superseded_ids: set[str] = set()
    stale_ids: list[str] = []
    transient_policy = adapter.config.freshness_policies.get("transient")

    if transient_policy is not None and transient_policy.auto_supersede_allowed:
        for group in by_key.values():
            transient_group = [c for c in group if c.claim_nature == "transient"]
            if len(transient_group) < 2:
                continue
            ordered = sorted(transient_group, key=_effective_time, reverse=True)
            newest = ordered[0]
            newest_auth = _authority_rank(newest)
            for older in ordered[1:]:
                if (
                    _effective_time(newest) > _effective_time(older)
                    and newest_auth >= _authority_rank(older)
                    and _normalize_value(newest.value) != _normalize_value(older.value)
                ):
                    superseded_ids.add(older.id)
                    claim_statuses[older.id] = "superseded"
                    relations.append(
                        RelationResult(
                            from_claim_id=newest.id,
                            to_claim_id=older.id,
                            relation_type="supersedes",
                            origin="deterministic_rule",
                        )
                    )

    for c in claims:
        if c.id in superseded_ids:
            continue
        policy = adapter.config.freshness_policies.get(c.claim_nature)
        if policy and policy.ttl_hours is not None:
            if now - _effective_time(c) > timedelta(hours=policy.ttl_hours):
                stale_ids.append(c.id)
                if claim_statuses[c.id] == "verified":
                    claim_statuses[c.id] = "stale"

    if not superseded_ids and not stale_ids:
        return (
            VerificationResult(
                rule_id="RULE-TEMP-01",
                rule_version="1.0",
                status="pass",
                explanation="All active claims are within domain freshness thresholds.",
                affected_claim_ids=[],
            ),
            superseded_ids,
        )

    return (
        VerificationResult(
            rule_id="RULE-TEMP-01",
            rule_version="1.0",
            status="warning",
            explanation=(
                f"Temporal reasoning: {len(superseded_ids)} transient claim(s) superseded; "
                f"{len(stale_ids)} claim(s) exceeded freshness TTL."
            ),
            affected_claim_ids=sorted(list(superseded_ids) + stale_ids),
        ),
        superseded_ids,
    )


def _evaluate_conflicts(
    by_key: dict[tuple[str, str], list[ClaimSnapshot]],
    superseded_ids: set[str],
    claim_statuses: dict[str, str],
    relations: list[RelationResult],
) -> VerificationResult:
    """RULE-CONF-01: Detect contradictory active claims and preserve both sides."""
    conflicted_ids: set[str] = set()
    for group in by_key.values():
        active = [c for c in group if c.id not in superseded_ids]
        if len(active) < 2:
            continue
        distinct_vals = {_normalize_value(c.value): c for c in active}
        if len(distinct_vals) <= 1:
            continue
        anchor = active[0]
        for other in active[1:]:
            if _normalize_value(anchor.value) != _normalize_value(other.value):
                relations.append(
                    RelationResult(
                        from_claim_id=anchor.id,
                        to_claim_id=other.id,
                        relation_type="contradicts",
                        origin="deterministic_rule",
                    )
                )
        for c in active:
            conflicted_ids.add(c.id)
            claim_statuses[c.id] = "conflicted"

    if not conflicted_ids:
        return VerificationResult(
            rule_id="RULE-CONF-01",
            rule_version="1.0",
            status="pass",
            explanation="No contradictory claims detected among active evidence.",
            affected_claim_ids=[],
        )

    return VerificationResult(
        rule_id="RULE-CONF-01",
        rule_version="1.0",
        status="conflict",
        explanation=(
            f"Detected conflicting values across {len(conflicted_ids)} active claim(s). "
            "Both claims are preserved for human resolution."
        ),
        affected_claim_ids=sorted(conflicted_ids),
    )


def _evaluate_domain_safety(
    adapter: DomainAdapterRuntime,
    active_claims: list[ClaimSnapshot],
) -> list[VerificationResult]:
    """RULE-SAFE-01: Run domain-specific safety and clinical review triggers."""
    domain_findings = adapter.evaluate_domain_rules(active_claims)
    if not domain_findings:
        return [
            VerificationResult(
                rule_id="RULE-SAFE-01",
                rule_version="1.0",
                status="pass",
                explanation="No domain safety escalation triggers detected.",
                affected_claim_ids=[],
            )
        ]

    return [
        VerificationResult(
            rule_id=str(finding.get("rule_id", "RULE-SAFE-01")),
            rule_version=str(finding.get("rule_version", "1.0")),
            status=str(finding.get("status", "warning")),
            explanation=str(finding.get("explanation", "Domain rule triggered.")),
            affected_claim_ids=[str(cid) for cid in finding.get("affected_claim_ids", [])],
        )
        for finding in domain_findings
    ]


def _evaluate_information_gaps(
    adapter: DomainAdapterRuntime,
    active_claims: list[ClaimSnapshot],
) -> tuple[list[GapResult], VerificationResult]:
    """RULE-GAP-01: Detect missing required domain fields."""
    gaps: list[GapResult] = []
    for req in adapter.config.required_fields:
        matched_claim: ClaimSnapshot | None = None
        for c in active_claims:
            pred_match = c.predicate.strip().lower() == req.predicate.strip().lower()
            subj_match = c.subject.strip().lower() == req.subject.strip().lower()
            key_match = c.predicate.strip().lower() == req.field_key.strip().lower()
            if (subj_match and pred_match) or pred_match or key_match:
                if _normalize_value(c.value) not in {"", "unknown", "unspecified", "unresolved"}:
                    matched_claim = c
                    break
        gaps.append(
            GapResult(
                field_key=req.field_key,
                subject=req.subject,
                predicate=req.predicate,
                severity=req.severity,
                prompt_question=req.prompt_question,
                resolved=matched_claim is not None,
                resolved_by_claim_id=matched_claim.id if matched_claim else None,
            )
        )

    unresolved_critical = [g for g in gaps if not g.resolved and g.severity == "critical"]
    unresolved_recommended = [g for g in gaps if not g.resolved and g.severity == "recommended"]
    if unresolved_critical:
        result = VerificationResult(
            rule_id="RULE-GAP-01",
            rule_version="1.0",
            status="blocked",
            explanation=(
                f"Missing {len(unresolved_critical)} critical field(s): "
                + ", ".join(g.field_key for g in unresolved_critical)
            ),
            affected_claim_ids=[],
        )
    elif unresolved_recommended:
        result = VerificationResult(
            rule_id="RULE-GAP-01",
            rule_version="1.0",
            status="warning",
            explanation=(
                f"Missing {len(unresolved_recommended)} recommended field(s): "
                + ", ".join(g.field_key for g in unresolved_recommended)
            ),
            affected_claim_ids=[],
        )
    else:
        result = VerificationResult(
            rule_id="RULE-GAP-01",
            rule_version="1.0",
            status="pass",
            explanation="All required domain information fields are populated.",
            affected_claim_ids=[],
        )
    return gaps, result


def _evaluate_duplicates(
    duplicate_candidates: list[DuplicateCandidate] | None,
) -> VerificationResult:
    """RULE-DUP-01: Surface potential duplicate incidents without auto-merging."""
    dups = duplicate_candidates or []
    if not dups:
        return VerificationResult(
            rule_id="RULE-DUP-01",
            rule_version="1.0",
            status="pass",
            explanation="No duplicate incident candidates detected.",
            affected_claim_ids=[],
        )
    return VerificationResult(
        rule_id="RULE-DUP-01",
        rule_version="1.0",
        status="warning",
        explanation=(
            f"Found {len(dups)} potential duplicate incident(s): "
            + "; ".join(f"{d.title} ({d.similarity_reason})" for d in dups[:3])
        ),
        affected_claim_ids=[],
    )


def _evaluate_action_gate(
    verifications: list[VerificationResult],
    claims: list[ClaimSnapshot],
) -> tuple[VerificationResult, str, list[str]]:
    """RULE-GATE-01: Compute action approval eligibility from deterministic blockers."""
    blocking_statuses = {"blocked", "conflict", "safety_concern"}
    blocking_reasons = [
        f"[{v.rule_id}] {v.explanation}"
        for v in verifications
        if v.status in blocking_statuses
    ]
    if not claims:
        blocking_reasons.append("[RULE-GATE-01] No claims have been extracted yet.")

    gate_status = "blocked" if blocking_reasons else "ready_for_approval"
    gate_result = VerificationResult(
        rule_id="RULE-GATE-01",
        rule_version="1.0",
        status="blocked" if blocking_reasons else "pass",
        explanation=(
            "Action execution gate is BLOCKED until blockers are resolved or reviewed."
            if blocking_reasons
            else "All deterministic checks passed. Action is READY FOR HUMAN APPROVAL."
        ),
        affected_claim_ids=[],
    )
    return gate_result, gate_status, blocking_reasons


def evaluate_incident(
    *,
    adapter: DomainAdapterRuntime,
    assets: list[AssetSnapshot],
    claims: list[ClaimSnapshot],
    duplicate_candidates: list[DuplicateCandidate] | None = None,
    reference_time: datetime | None = None,
) -> EvaluationResult:
    """Pure deterministic verification engine. Never mutates DB state."""
    now = reference_time or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    relations: list[RelationResult] = []
    claim_statuses: dict[str, str] = {c.id: "verified" for c in claims}
    by_key = _group_claims_by_key(claims)

    prov_result = _evaluate_provenance(assets, claims, claim_statuses)
    temp_result, superseded_ids = _evaluate_temporal_rules(
        adapter, claims, by_key, claim_statuses, relations, now
    )
    conf_result = _evaluate_conflicts(by_key, superseded_ids, claim_statuses, relations)

    active_claims = [c for c in claims if c.id not in superseded_ids]
    safety_results = _evaluate_domain_safety(adapter, active_claims)
    gaps, gap_result = _evaluate_information_gaps(adapter, active_claims)
    dup_result = _evaluate_duplicates(duplicate_candidates)

    verifications: list[VerificationResult] = [
        prov_result,
        temp_result,
        conf_result,
        *safety_results,
        gap_result,
        dup_result,
    ]
    gate_result, gate_status, blocking_reasons = _evaluate_action_gate(verifications, claims)
    verifications.append(gate_result)

    return EvaluationResult(
        verifications=verifications,
        gaps=gaps,
        relations=relations,
        claim_statuses=claim_statuses,
        gate_status=gate_status,
        blocking_reasons=blocking_reasons,
    )
