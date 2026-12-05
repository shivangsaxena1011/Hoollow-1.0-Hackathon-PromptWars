from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.base import claim_value_text, extract_claim_value
from app.adapters.config import (
    ActionTemplate,
    DomainAdapterConfig,
    FreshnessPolicy,
    RequiredFieldRule,
)


class CivicWorkOrderPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: str = "municipal_work_order"
    issue_type: str
    location: str
    description: str
    supporting_claim_count: int = Field(ge=0)
    requires_human_approval: bool = True


class CivicAdapter:
    config = DomainAdapterConfig(
        domain_id="civic",
        display_name="Civic Infrastructure",
        adapter_version="1.0.0",
        entity_schemas={
            "allowed_subjects": ["road", "water_pipeline", "streetlight", "drainage"],
            "example_predicates": ["reported_as", "located_at", "severity", "blocked"],
        },
        required_fields=[
            RequiredFieldRule(
                field_key="issue_type",
                subject="infrastructure",
                predicate="issue_type",
                severity="critical",
                prompt_question="What specific civic infrastructure asset is affected?",
            ),
            RequiredFieldRule(
                field_key="location",
                subject="incident",
                predicate="located_at",
                severity="critical",
                prompt_question="What are the exact coordinates or landmark for the incident?",
            ),
            RequiredFieldRule(
                field_key="description",
                subject="incident",
                predicate="description",
                severity="recommended",
                prompt_question="Provide a concise operational description of the hazard.",
            ),
        ],
        freshness_policies={
            "transient": FreshnessPolicy(
                claim_nature="transient", ttl_hours=24, auto_supersede_allowed=True
            ),
            "persistent": FreshnessPolicy(
                claim_nature="persistent", ttl_hours=None, auto_supersede_allowed=False
            ),
        },
        action_templates=[
            ActionTemplate(
                action_type="municipal_work_order",
                title="Municipal Inspection & Work Order",
                description="Evidence-backed municipal inspection request awaiting human approval.",
            )
        ],
        approval_roles={"municipal_work_order": ["analyst", "responder"]},
    )

    def evaluate_domain_rules(self, claims: list[Any]) -> list[dict[str, Any]]:
        findings: list[dict[str, Any]] = []
        hazard_ids: list[str] = []
        for c in claims:
            text = claim_value_text(getattr(c, "value", "")).lower()
            if any(k in text for k in ("electrical", "live wire", "gas leak", "collapse")):
                hazard_ids.append(str(getattr(c, "id", "")))
        if hazard_ids:
            findings.append(
                {
                    "rule_id": "RULE-SAFE-01",
                    "rule_version": "1.0",
                    "status": "safety_concern",
                    "explanation": (
                        "Civic hazard involves electrical, gas, or structural collapse risk; "
                        "requires qualified responder safety review."
                    ),
                    "affected_claim_ids": hazard_ids,
                }
            )
        return findings

    def compile_payload(
        self,
        claims: list[Any],
        verifications: list[dict[str, Any]],
    ) -> dict[str, Any]:
        issue_type = extract_claim_value(
            claims, ("issue_type", "reported_as"), "civic_infrastructure_issue"
        )
        location = extract_claim_value(claims, ("located_at", "location"), "unresolved")
        description = extract_claim_value(
            claims,
            ("description", "observed_damage", "severity"),
            "Compiled from verified civic evidence claims.",
        )
        return {
            "action_type": "municipal_work_order",
            "issue_type": issue_type,
            "location": location,
            "description": description,
            "supporting_claim_count": len(claims),
            "requires_human_approval": True,
        }

    def validate_output(self, payload: dict[str, Any]) -> dict[str, Any]:
        return CivicWorkOrderPayload.model_validate(payload).model_dump()
