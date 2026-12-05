from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.adapters.base import DomainAdapterRuntime
from app.core.verification.engine import (
    AssetSnapshot,
    ClaimSnapshot,
    DuplicateCandidate,
    evaluate_incident,
)


@dataclass(frozen=True)
class HypotheticalAssumption:
    assumption_id: str
    assumption_type: str  # add_claim | resolve_conflict | override_claim | assume_gap_filled
    subject: str
    predicate: str
    value: Any
    target_claim_id: str | None = None
    rationale: str = ""


@dataclass(frozen=True)
class SimulationOutput:
    verified_facts: list[dict[str, Any]]
    hypothetical_assumptions: list[dict[str, Any]]
    rule_derived_results: list[dict[str, Any]]
    action_eligibility_delta: dict[str, Any]


def run_counterfactual_simulation(
    *,
    adapter: DomainAdapterRuntime,
    assets: list[AssetSnapshot],
    claims: list[ClaimSnapshot],
    assumptions: list[HypotheticalAssumption],
    duplicate_candidates: list[DuplicateCandidate] | None = None,
) -> SimulationOutput:
    """
    4-layer Counterfactual Crisis Simulator.
    Operates strictly on deep-copied in-memory snapshots. Never mutates DB state.
    """
    baseline = evaluate_incident(
        adapter=adapter,
        assets=assets,
        claims=claims,
        duplicate_candidates=duplicate_candidates,
    )

    verified_facts = [
        {
            "claim_id": c.id,
            "subject": c.subject,
            "predicate": c.predicate,
            "value": c.value,
            "provenance_status": c.provenance_status,
            "baseline_verification_status": baseline.claim_statuses.get(c.id, "unverified"),
        }
        for c in claims
    ]

    simulated_claims = [copy.deepcopy(c) for c in claims]
    now = datetime.now(timezone.utc)

    for assumption in assumptions:
        if assumption.assumption_type == "resolve_conflict":
            # Supersede conflicting claims on (subject, predicate) with chosen resolution
            simulated_claims = [
                c
                for c in simulated_claims
                if not (
                    c.subject.strip().lower() == assumption.subject.strip().lower()
                    and c.predicate.strip().lower() == assumption.predicate.strip().lower()
                )
            ]
            simulated_claims.append(
                ClaimSnapshot(
                    id=f"sim-{assumption.assumption_id}",
                    subject=assumption.subject,
                    predicate=assumption.predicate,
                    value=assumption.value,
                    claim_type="hypothesis",
                    claim_nature="persistent",
                    provenance_status="verified_span",
                    verification_status="hypothetical",
                    extracted_at=now,
                    event_time=now,
                    observed_at=now,
                    authority_rank=3,
                    is_hypothetical=True,
                )
            )
        elif assumption.assumption_type == "override_claim" and assumption.target_claim_id:
            for c in simulated_claims:
                if c.id == assumption.target_claim_id:
                    c.value = assumption.value
                    c.is_hypothetical = True
                    c.provenance_status = "verified_span"
        else:
            # add_claim or assume_gap_filled
            simulated_claims.append(
                ClaimSnapshot(
                    id=f"sim-{assumption.assumption_id}",
                    subject=assumption.subject,
                    predicate=assumption.predicate,
                    value=assumption.value,
                    claim_type="hypothesis",
                    claim_nature="persistent",
                    provenance_status="verified_span",
                    verification_status="hypothetical",
                    extracted_at=now,
                    event_time=now,
                    observed_at=now,
                    authority_rank=2,
                    is_hypothetical=True,
                )
            )

    simulated = evaluate_incident(
        adapter=adapter,
        assets=assets,
        claims=simulated_claims,
        duplicate_candidates=duplicate_candidates,
    )

    hypothetical_list = [
        {
            "assumption_id": a.assumption_id,
            "assumption_type": a.assumption_type,
            "subject": a.subject,
            "predicate": a.predicate,
            "value": a.value,
            "target_claim_id": a.target_claim_id,
            "rationale": a.rationale,
            "epistemic_label": "HYPOTHETICAL_UNVERIFIED",
        }
        for a in assumptions
    ]

    rule_derived = [
        {
            "rule_id": v.rule_id,
            "rule_version": v.rule_version,
            "status": v.status,
            "explanation": v.explanation,
            "affected_claim_ids": v.affected_claim_ids,
        }
        for v in simulated.verifications
    ]

    delta = {
        "before_gate_status": baseline.gate_status,
        "after_gate_status": simulated.gate_status,
        "gate_changed": baseline.gate_status != simulated.gate_status,
        "before_blocking_reasons": baseline.blocking_reasons,
        "after_blocking_reasons": simulated.blocking_reasons,
        "resolved_blockers": [
            r for r in baseline.blocking_reasons if r not in simulated.blocking_reasons
        ],
        "new_blockers": [
            r for r in simulated.blocking_reasons if r not in baseline.blocking_reasons
        ],
        "unresolved_gaps_before": sum(1 for g in baseline.gaps if not g.resolved),
        "unresolved_gaps_after": sum(1 for g in simulated.gaps if not g.resolved),
    }

    return SimulationOutput(
        verified_facts=verified_facts,
        hypothetical_assumptions=hypothetical_list,
        rule_derived_results=rule_derived,
        action_eligibility_delta=delta,
    )
