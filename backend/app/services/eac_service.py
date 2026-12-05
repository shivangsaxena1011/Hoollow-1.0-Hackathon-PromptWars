from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.adapters.base import claim_value_text
from app.adapters.registry import get_adapter
from app.core.audit.chain import append_audit_event, verify_audit_chain
from app.core.auth.rbac import ActorContext, redact_healthcare_for_role
from app.core.simulation.simulator import HypotheticalAssumption, run_counterfactual_simulation
from app.core.verification.engine import (
    AssetSnapshot,
    ClaimSnapshot,
    DuplicateCandidate,
    evaluate_incident,
)
from app.models.action_approval import ActionApproval
from app.models.action_proposal import ActionProposal
from app.models.claim import Claim
from app.models.claim_source import ClaimSource
from app.models.event import Event
from app.models.evidence import EvidenceAsset
from app.models.evidence_relation import EvidenceRelation
from app.models.incident import Incident
from app.models.information_gap import InformationGap
from app.models.simulation import Simulation
from app.models.verification import Verification
from app.schemas.eac import (
    AuditHistoryOut,
    EvidenceGraphOut,
    GraphEdgeOut,
    GraphNodeOut,
    SimulationAssumptionIn,
    VerificationBundleOut,
)


def _get_incident_or_404(db: Session, incident_id: uuid.UUID) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident {incident_id} not found.",
        )
    return incident


def _build_snapshots(
    db: Session, incident: Incident
) -> tuple[list[AssetSnapshot], list[ClaimSnapshot], list[DuplicateCandidate]]:
    assets = db.execute(
        select(EvidenceAsset).where(EvidenceAsset.incident_id == incident.id)
    ).scalars().all()
    claims = db.execute(
        select(Claim).where(Claim.incident_id == incident.id).order_by(Claim.created_at.asc())
    ).scalars().all()

    asset_snaps = [
        AssetSnapshot(
            id=str(a.id),
            original_filename=a.original_filename,
            integrity_status=a.integrity_status,
            scan_status=a.scan_status,
            processing_status=a.processing_status,
            captured_at=a.captured_at,
        )
        for a in assets
    ]
    claim_snaps = [
        ClaimSnapshot(
            id=str(c.id),
            subject=c.subject,
            predicate=c.predicate,
            value=c.value,
            claim_type=c.claim_type,
            claim_nature=c.claim_nature,
            provenance_status=c.provenance_status,
            verification_status=c.verification_status,
            extracted_at=c.extracted_at,
            event_time=c.event_time,
            observed_at=c.observed_at,
            model_confidence=c.model_confidence,
        )
        for c in claims
    ]

    others = db.execute(
        select(Incident).where(
            Incident.domain_id == incident.domain_id,
            Incident.id != incident.id,
        )
    ).scalars().all()
    base_tokens = {w.lower() for w in incident.title.split() if len(w) > 3}
    duplicates: list[DuplicateCandidate] = []
    for other in others:
        other_tokens = {w.lower() for w in other.title.split() if len(w) > 3}
        overlap = base_tokens & other_tokens
        if len(overlap) >= 2:
            duplicates.append(
                DuplicateCandidate(
                    incident_id=str(other.id),
                    title=other.title,
                    domain_id=other.domain_id,
                    similarity_reason=f"Shared keywords: {', '.join(sorted(overlap)[:3])}",
                )
            )
    return asset_snaps, claim_snaps, duplicates


def verify_incident(
    db: Session,
    *,
    incident_id: uuid.UUID,
    actor: ActorContext,
) -> VerificationBundleOut:
    incident = _get_incident_or_404(db, incident_id)
    adapter = get_adapter(incident.domain_id)
    asset_snaps, claim_snaps, duplicates = _build_snapshots(db, incident)

    result = evaluate_incident(
        adapter=adapter,
        assets=asset_snaps,
        claims=claim_snaps,
        duplicate_candidates=duplicates,
    )

    # Persist claim verification statuses
    db_claims = db.execute(select(Claim).where(Claim.incident_id == incident.id)).scalars().all()
    for c in db_claims:
        new_status = result.claim_statuses.get(str(c.id))
        if new_status:
            c.verification_status = new_status

    # Replace deterministic verifications & relations for this incident
    db.execute(delete(Verification).where(Verification.incident_id == incident.id))
    db.execute(
        delete(EvidenceRelation).where(
            EvidenceRelation.incident_id == incident.id,
            EvidenceRelation.origin == "deterministic_rule",
        )
    )
    db.execute(delete(InformationGap).where(InformationGap.incident_id == incident.id))
    db.execute(delete(Event).where(Event.incident_id == incident.id))

    now = datetime.now(timezone.utc)
    ver_rows: list[Verification] = []
    for vr in result.verifications:
        row = Verification(
            incident_id=incident.id,
            rule_id=vr.rule_id,
            rule_version=vr.rule_version,
            status=vr.status,
            explanation=vr.explanation,
            affected_claim_ids=vr.affected_claim_ids,
            evaluated_at=now,
        )
        db.add(row)
        ver_rows.append(row)

    rel_rows: list[EvidenceRelation] = []
    for rel in result.relations:
        row_rel = EvidenceRelation(
            incident_id=incident.id,
            from_claim_id=uuid.UUID(rel.from_claim_id),
            to_claim_id=uuid.UUID(rel.to_claim_id),
            relation_type=rel.relation_type,
            origin=rel.origin,
        )
        db.add(row_rel)
        rel_rows.append(row_rel)

    gap_rows: list[InformationGap] = []
    for gap in result.gaps:
        row_gap = InformationGap(
            incident_id=incident.id,
            field_key=gap.field_key,
            subject=gap.subject,
            predicate=gap.predicate,
            severity=gap.severity,
            prompt_question=gap.prompt_question,
            resolved=gap.resolved,
            resolved_by_claim_id=(
                uuid.UUID(gap.resolved_by_claim_id) if gap.resolved_by_claim_id else None
            ),
        )
        db.add(row_gap)
        gap_rows.append(row_gap)

    # Sync chronological timeline events from claims
    for c in db_claims:
        db.add(
            Event(
                incident_id=incident.id,
                event_type=c.claim_type,
                title=f"{c.subject}: {c.predicate}",
                detail=claim_value_text(c.value),
                event_time=c.event_time or c.extracted_at,
                observed_at=c.observed_at,
                recorded_at=c.extracted_at,
                source_claim_id=c.id,
            )
        )

    # Refresh pending (non-decided) ActionProposals so resolving gaps unblocks them
    pending_actions = db.execute(
        select(ActionProposal).where(
            ActionProposal.incident_id == incident.id,
            ActionProposal.gate_status.in_(["blocked", "ready_for_approval"]),
        )
    ).scalars().all()
    if pending_actions:
        ver_dicts = [
            {"rule_id": v.rule_id, "status": v.status, "explanation": v.explanation}
            for v in ver_rows
        ]
        refreshed_payload = adapter.validate_output(
            adapter.compile_payload(list(db_claims), ver_dicts)
        )
        for act in pending_actions:
            act.gate_status = result.gate_status
            act.blocking_reasons = result.blocking_reasons
            act.payload = refreshed_payload

    append_audit_event(
        db,
        incident_id=incident.id,
        event_type="incident_verified",
        actor_id=actor.actor_id,
        payload={
            "gate_status": result.gate_status,
            "blocking_reasons_count": len(result.blocking_reasons),
            "claims_evaluated": len(db_claims),
        },
    )
    db.commit()

    return VerificationBundleOut(
        incident_id=incident.id,
        gate_status=result.gate_status,
        blocking_reasons=result.blocking_reasons,
        verifications=ver_rows,  # type: ignore[arg-type]
        gaps=gap_rows,  # type: ignore[arg-type]
        relations=rel_rows,  # type: ignore[arg-type]
    )


def resolve_gap_with_claim(
    db: Session,
    *,
    incident_id: uuid.UUID,
    gap_id: uuid.UUID,
    value_text: str,
    actor: ActorContext,
) -> VerificationBundleOut:
    incident = _get_incident_or_404(db, incident_id)
    gap = db.get(InformationGap, gap_id)
    if gap is None or gap.incident_id != incident.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Information gap not found."
        )

    # Create a human-entered EvidenceAsset + verified ClaimSource + Claim
    now = datetime.now(timezone.utc)
    raw_bytes = value_text.encode("utf-8")
    digest = hashlib.sha256(raw_bytes).hexdigest()
    asset = EvidenceAsset(
        incident_id=incident.id,
        original_filename=f"operator_gap_resolution_{gap.field_key}.txt",
        storage_key=f"inline/{incident.id}/{uuid.uuid4()}.txt",
        sha256=digest,
        declared_mime_type="text/plain",
        detected_mime_type="text/plain",
        byte_size=len(raw_bytes),
        captured_at=now,
        integrity_status="valid",
        scan_status="skipped_local_dev",
        processing_status="processed",
        extracted_text_cache={"text": value_text},
    )
    db.add(asset)
    db.flush()

    claim = Claim(
        incident_id=incident.id,
        subject=gap.subject,
        predicate=gap.predicate,
        value={"text": value_text, "authority": actor.actor_role},
        claim_type="reported",
        claim_nature="persistent",
        provenance_status="resolved",
        verification_status="unverified",
        model_confidence=1.0,
        extraction_model="human_operator_input",
        extraction_model_version="1.0",
        prompt_version="manual_gap_resolution_v1",
        extraction_request_id=f"gap-{gap.id}",
        extracted_at=now,
        event_time=now,
        observed_at=now,
    )
    db.add(claim)
    db.flush()

    db.add(
        ClaimSource(
            claim_id=claim.id,
            asset_id=asset.id,
            source_location={"type": "text", "char_start": 0, "char_end": len(value_text)},
            excerpt=value_text[:500],
            provenance_validation_status="resolved",
        )
    )

    append_audit_event(
        db,
        incident_id=incident.id,
        event_type="gap_resolved",
        actor_id=actor.actor_id,
        payload={"gap_id": str(gap.id), "field_key": gap.field_key, "claim_id": str(claim.id)},
    )
    db.flush()
    return verify_incident(db, incident_id=incident.id, actor=actor)


def compile_action_proposal(
    db: Session,
    *,
    incident_id: uuid.UUID,
    actor: ActorContext,
) -> ActionProposal:
    bundle = verify_incident(db, incident_id=incident_id, actor=actor)
    incident = _get_incident_or_404(db, incident_id)
    adapter = get_adapter(incident.domain_id)

    claims = db.execute(select(Claim).where(Claim.incident_id == incident.id)).scalars().all()
    ver_dicts = [
        {"rule_id": v.rule_id, "status": v.status, "explanation": v.explanation}
        for v in bundle.verifications
    ]
    raw_payload = adapter.compile_payload(list(claims), ver_dicts)
    validated_payload = adapter.validate_output(raw_payload)

    template = adapter.config.action_templates[0]
    required_roles = adapter.config.approval_roles.get(template.action_type, ["responder"])

    proposal = ActionProposal(
        incident_id=incident.id,
        adapter_type=incident.domain_id,
        action_type=template.action_type,
        title=template.title,
        gate_status=bundle.gate_status,
        payload=validated_payload,
        blocking_reasons=bundle.blocking_reasons,
        required_roles=required_roles,
    )
    db.add(proposal)
    db.flush()

    append_audit_event(
        db,
        incident_id=incident.id,
        event_type="action_compiled",
        actor_id=actor.actor_id,
        payload={
            "action_id": str(proposal.id),
            "action_type": proposal.action_type,
            "gate_status": proposal.gate_status,
        },
    )
    db.commit()
    db.refresh(proposal)
    return proposal


def decide_action(
    db: Session,
    *,
    action_id: uuid.UUID,
    decision: str,
    rationale: str,
    actor: ActorContext,
) -> ActionProposal:
    action = db.get(ActionProposal, action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Action proposal not found."
        )

    if actor.actor_role == "citizen":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Citizen role is not permitted to approve, reject, or acknowledge actions.",
        )

    if decision == "acknowledged":
        if actor.actor_role not in {"responder", "clinician_reviewer"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only responder or clinician_reviewer roles can acknowledge an action.",
            )
        if action.gate_status != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Action must be approved before it can be acknowledged.",
            )
    else:
        allowed_roles = set(action.required_roles or ["responder"])
        if actor.actor_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{actor.actor_role}' cannot decide this action. "
                    f"Required roles: {sorted(allowed_roles)}"
                ),
            )
        if action.gate_status in {"approved", "rejected", "acknowledged"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Action is already '{action.gate_status}' and cannot be re-decided.",
            )
        if decision == "approved" and action.gate_status == "blocked":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Cannot approve an action whose gate_status is 'blocked'. "
                    "Resolve blockers first."
                ),
            )

    approval = ActionApproval(
        action_id=action.id,
        actor_id=actor.actor_id,
        actor_role=actor.actor_role,
        decision=decision,
        rationale=rationale,
    )
    db.add(approval)
    action.gate_status = decision

    append_audit_event(
        db,
        incident_id=action.incident_id,
        event_type=f"action_{decision}",
        actor_id=actor.actor_id,
        payload={
            "action_id": str(action.id),
            "actor_role": actor.actor_role,
            "decision": decision,
        },
    )
    db.commit()
    db.refresh(action)
    return action


def run_simulation_for_incident(
    db: Session,
    *,
    incident_id: uuid.UUID,
    assumptions: list[SimulationAssumptionIn],
    actor: ActorContext,
) -> Simulation:
    incident = _get_incident_or_404(db, incident_id)
    adapter = get_adapter(incident.domain_id)
    asset_snaps, claim_snaps, duplicates = _build_snapshots(db, incident)

    sim_output = run_counterfactual_simulation(
        adapter=adapter,
        assets=asset_snaps,
        claims=claim_snaps,
        assumptions=[
            HypotheticalAssumption(
                assumption_id=a.assumption_id,
                assumption_type=a.assumption_type,
                subject=a.subject,
                predicate=a.predicate,
                value=a.value,
                target_claim_id=a.target_claim_id,
                rationale=a.rationale,
            )
            for a in assumptions
        ],
        duplicate_candidates=duplicates,
    )

    sim_record = Simulation(
        incident_id=incident.id,
        actor_id=actor.actor_id,
        verified_facts=sim_output.verified_facts,
        hypothetical_assumptions=sim_output.hypothetical_assumptions,
        rule_derived_results=sim_output.rule_derived_results,
        action_eligibility_delta=sim_output.action_eligibility_delta,
    )
    db.add(sim_record)
    append_audit_event(
        db,
        incident_id=incident.id,
        event_type="simulation_executed",
        actor_id=actor.actor_id,
        payload={
            "simulation_id": str(sim_record.id),
            "assumption_count": len(assumptions),
            "gate_changed": sim_output.action_eligibility_delta.get("gate_changed"),
        },
    )
    db.commit()
    db.refresh(sim_record)
    return sim_record


def build_evidence_graph(db: Session, *, incident_id: uuid.UUID) -> EvidenceGraphOut:
    incident = _get_incident_or_404(db, incident_id)
    assets = db.execute(
        select(EvidenceAsset).where(EvidenceAsset.incident_id == incident.id)
    ).scalars().all()
    claims = db.execute(select(Claim).where(Claim.incident_id == incident.id)).scalars().all()
    sources = db.execute(
        select(ClaimSource).join(Claim).where(Claim.incident_id == incident.id)
    ).scalars().all()
    relations = db.execute(
        select(EvidenceRelation).where(EvidenceRelation.incident_id == incident.id)
    ).scalars().all()
    verifications = db.execute(
        select(Verification).where(Verification.incident_id == incident.id)
    ).scalars().all()
    actions = db.execute(
        select(ActionProposal).where(ActionProposal.incident_id == incident.id)
    ).scalars().all()

    nodes: list[GraphNodeOut] = []
    edges: list[GraphEdgeOut] = []

    for a in assets:
        nodes.append(
            GraphNodeOut(
                id=f"asset-{a.id}",
                node_type="evidence_asset",
                label=a.original_filename,
                status=a.processing_status,
                metadata={"mime": a.detected_mime_type, "sha256": a.sha256[:12]},
            )
        )

    for c in claims:
        nodes.append(
            GraphNodeOut(
                id=f"claim-{c.id}",
                node_type="claim",
                label=f"{c.subject}.{c.predicate}: {claim_value_text(c.value)[:48]}",
                status=c.verification_status,
                metadata={"provenance": c.provenance_status, "nature": c.claim_nature},
            )
        )

    for src in sources:
        edges.append(
            GraphEdgeOut(
                id=f"src-{src.id}",
                source=f"asset-{src.asset_id}",
                target=f"claim-{src.claim_id}",
                relation="extracted_from",
            )
        )

    for rel in relations:
        edges.append(
            GraphEdgeOut(
                id=f"rel-{rel.id}",
                source=f"claim-{rel.from_claim_id}",
                target=f"claim-{rel.to_claim_id}",
                relation=rel.relation_type,
            )
        )

    for v in verifications:
        nodes.append(
            GraphNodeOut(
                id=f"ver-{v.id}",
                node_type="verification",
                label=f"{v.rule_id} ({v.status})",
                status=v.status,
                metadata={"explanation": v.explanation[:100]},
            )
        )
        for cid in v.affected_claim_ids:
            edges.append(
                GraphEdgeOut(
                    id=f"ver-edge-{v.id}-{cid}",
                    source=f"claim-{cid}",
                    target=f"ver-{v.id}",
                    relation="evaluated_by",
                )
            )

    for act in actions:
        nodes.append(
            GraphNodeOut(
                id=f"act-{act.id}",
                node_type="action_proposal",
                label=act.title,
                status=act.gate_status,
                metadata={"action_type": act.action_type},
            )
        )
        for v in verifications:
            if v.rule_id == "RULE-GATE-01":
                edges.append(
                    GraphEdgeOut(
                        id=f"gate-{v.id}-{act.id}",
                        source=f"ver-{v.id}",
                        target=f"act-{act.id}",
                        relation="gates",
                    )
                )

    return EvidenceGraphOut(incident_id=incident.id, nodes=nodes, edges=edges)


def get_audit_history(db: Session, *, incident_id: uuid.UUID) -> AuditHistoryOut:
    _get_incident_or_404(db, incident_id)
    check = verify_audit_chain(db, incident_id=incident_id)
    from app.models.audit_event import AuditEvent

    events = db.execute(
        select(AuditEvent)
        .where(AuditEvent.incident_id == incident_id)
        .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
    ).scalars().all()
    return AuditHistoryOut(
        incident_id=incident_id,
        chain_valid=check.valid,
        checked_count=check.checked_count,
        broken_event_id=check.broken_event_id,
        reason=check.reason,
        events=events,  # type: ignore[arg-type]
    )


def redact_action_for_actor(action: ActionProposal, actor: ActorContext) -> ActionProposal:
    if action.adapter_type == "healthcare":
        action.payload = redact_healthcare_for_role(action.payload, actor.actor_role)
    return action
