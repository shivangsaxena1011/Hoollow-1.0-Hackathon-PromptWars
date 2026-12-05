from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.base import claim_value_text, extract_claim_value
from app.adapters.config import (
    ActionTemplate,
    DomainAdapterConfig,
    FreshnessPolicy,
    RequiredFieldRule,
)


class DisasterBriefPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: str = "disaster_coordination_brief"
    incident_type: str
    location: str
    reported_time: str
    supporting_claim_count: int = Field(ge=0)
    requires_human_approval: bool = True


class DisasterAdapter:
    config = DomainAdapterConfig(
        domain_id="disaster",
        display_name="Disaster Response",
        adapter_version="1.0.0",
        entity_schemas={
            "allowed_subjects": ["flood", "blocked_route", "shelter", "resource_request"],
            "example_predicates": ["status", "located_at", "severity", "capacity"],
        },
        required_fields=[
            RequiredFieldRule(
                field_key="location",
                subject="incident",
                predicate="located_at",
                severity="critical",
                prompt_question="Where is the affected zone or blocked route located?",
            ),
            RequiredFieldRule(
                field_key="incident_type",
                subject="disaster",
                predicate="incident_type",
                severity="critical",
                prompt_question="What is the primary hazard or disaster event type?",
            ),
            RequiredFieldRule(
                field_key="time",
                subject="disaster",
                predicate="event_time",
                severity="critical",
                prompt_question="When was this condition observed or reported?",
            ),
        ],
        freshness_policies={
            "transient": FreshnessPolicy(
                claim_nature="transient", ttl_hours=6, auto_supersede_allowed=True
            ),
            "persistent": FreshnessPolicy(
                claim_nature="persistent", ttl_hours=None, auto_supersede_allowed=False
            ),
        },
        action_templates=[
            ActionTemplate(
                action_type="disaster_coordination_brief",
                title="Disaster Coordination Brief",
                description="Verified incident brief and resource coordination proposal.",
            )
        ],
        approval_roles={"disaster_coordination_brief": ["analyst", "responder"]},
    )

    def evaluate_domain_rules(self, claims: list[Any]) -> list[dict[str, Any]]:
        findings: list[dict[str, Any]] = []
        trapped_ids: list[str] = []
        for c in claims:
            text = claim_value_text(getattr(c, "value", "")).lower()
            if any(k in text for k in ("trapped", "isolated", "life-threatening", "rising water")):
                trapped_ids.append(str(getattr(c, "id", "")))
        if trapped_ids:
            findings.append(
                {
                    "rule_id": "RULE-SAFE-01",
                    "rule_version": "1.0",
                    "status": "safety_concern",
                    "explanation": (
                        "Life-safety rescue or entrapment signal detected; "
                        "requires immediate responder safety review."
                    ),
                    "affected_claim_ids": trapped_ids,
                }
            )
        return findings

    def compile_payload(
        self,
        claims: list[Any],
        verifications: list[dict[str, Any]],
    ) -> dict[str, Any]:
        incident_type = extract_claim_value(
            claims, ("incident_type", "status", "hazard"), "disaster_event"
        )
        location = extract_claim_value(claims, ("located_at", "location"), "unresolved")
        reported_time = extract_claim_value(
            claims, ("event_time", "reported_time"), "see_claim_timestamps"
        )
        return {
            "action_type": "disaster_coordination_brief",
            "incident_type": incident_type,
            "location": location,
            "reported_time": reported_time,
            "supporting_claim_count": len(claims),
            "requires_human_approval": True,
        }

    def validate_output(self, payload: dict[str, Any]) -> dict[str, Any]:
        return DisasterBriefPayload.model_validate(payload).model_dump()
