from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class VerificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    rule_id: str
    rule_version: str
    status: str
    explanation: str
    affected_claim_ids: list[Any]
    evaluated_at: datetime


class InformationGapOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    field_key: str
    subject: str
    predicate: str
    severity: str
    prompt_question: str
    resolved: bool
    resolved_by_claim_id: uuid.UUID | None = None
    created_at: datetime


class EvidenceRelationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    from_claim_id: uuid.UUID
    to_claim_id: uuid.UUID
    relation_type: str
    origin: str


class VerificationBundleOut(BaseModel):
    incident_id: uuid.UUID
    gate_status: str
    blocking_reasons: list[str]
    verifications: list[VerificationOut]
    gaps: list[InformationGapOut]
    relations: list[EvidenceRelationOut]


class ResolveGapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value_text: str = Field(min_length=1, max_length=2000)


class TimelineEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    event_type: str
    title: str
    detail: str | None = None
    event_time: datetime | None = None
    observed_at: datetime | None = None
    recorded_at: datetime
    source_claim_id: uuid.UUID | None = None


class GraphNodeOut(BaseModel):
    id: str
    node_type: Literal["evidence_asset", "claim", "verification", "action_proposal"]
    label: str
    status: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeOut(BaseModel):
    id: str
    source: str
    target: str
    relation: str


class EvidenceGraphOut(BaseModel):
    incident_id: uuid.UUID
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]


class SimulationAssumptionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assumption_id: str = Field(min_length=1, max_length=64)
    assumption_type: Literal[
        "add_claim", "resolve_conflict", "override_claim", "assume_gap_filled"
    ]
    subject: str = Field(min_length=1, max_length=128)
    predicate: str = Field(min_length=1, max_length=128)
    value: Any
    target_claim_id: str | None = None
    rationale: str = Field(default="", max_length=500)


class SimulationRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: uuid.UUID
    assumptions: list[SimulationAssumptionIn] = Field(min_length=1)


class SimulationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    actor_id: str
    verified_facts: list[Any]
    hypothetical_assumptions: list[Any]
    rule_derived_results: list[Any]
    action_eligibility_delta: dict[str, Any]
    created_at: datetime


class ActionApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action_id: uuid.UUID
    actor_id: str
    actor_role: str
    decision: str
    rationale: str
    decided_at: datetime


class ActionProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    adapter_type: str
    action_type: str
    title: str
    gate_status: str
    payload: dict[str, Any]
    blocking_reasons: list[Any]
    required_roles: list[Any]
    created_at: datetime
    approvals: list[ActionApprovalOut] = Field(default_factory=list)


class CompileActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: uuid.UUID


class DecideActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    rationale: str = Field(min_length=3, max_length=1000)


class AcknowledgeActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rationale: str = Field(default="Acknowledged by responder.", min_length=3, max_length=1000)


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID | None = None
    prev_event_hash: str
    event_type: str
    actor_id: str
    redacted_payload: dict[str, Any]
    schema_version: str
    created_at: datetime
    event_hash: str


class AuditHistoryOut(BaseModel):
    incident_id: uuid.UUID
    chain_valid: bool
    checked_count: int
    broken_event_id: str | None = None
    reason: str | None = None
    events: list[AuditEventOut]


class QRTokenIssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issued_to_role: Literal["responder", "clinician_reviewer", "analyst"] = "responder"
    ttl_minutes: int = Field(default=15, ge=1, le=120)


class QRTokenIssueOut(BaseModel):
    jti: uuid.UUID
    action_id: uuid.UUID
    issued_to_role: str
    expires_at: datetime
    token: str
    scope: str = "handoff:read"


class QRTokenRedeemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=10)


class QRTokenRedeemOut(BaseModel):
    jti: uuid.UUID
    action_id: uuid.UUID
    redeemed_by: str
    redeemed_at: datetime
    action: ActionProposalOut


class OverviewOut(BaseModel):
    auth_mode: str = "development_simulated"
    total_incidents: int
    open_incidents: int
    conflicted_claims: int
    unresolved_gaps: int
    pending_approvals: int
    audit_chain_valid: bool
    external_integrations_status: dict[str, str]
