from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.base import claim_value_text, extract_claim_value
from app.adapters.config import (
    ActionTemplate,
    DomainAdapterConfig,
    FreshnessPolicy,
    RequiredFieldRule,
)


class ClinicalSbarPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: str = "clinical_sbar_handoff"
    handoff_context: str
    clinical_review_required: bool = True
    supporting_claim_count: int = Field(ge=0)
    requires_human_approval: bool = True


class HealthcareAdapter:
    config = DomainAdapterConfig(
        domain_id="healthcare",
        display_name="Healthcare Handoff",
        adapter_version="1.0.0",
        entity_schemas={
            "allowed_subjects": [
                "patient_report",
                "symptom",
                "allergy",
                "medication",
                "clinical_document",
            ],
            "example_predicates": ["has_allergy", "prescribed", "reported_symptom", "dosage"],
        },
        required_fields=[
            RequiredFieldRule(
                field_key="handoff_context",
                subject="patient_report",
                predicate="handoff_context",
                severity="critical",
                prompt_question=(
                    "What is the immediate clinical handoff context or chief complaint?"
                ),
            ),
            RequiredFieldRule(
                field_key="allergies_confirmed",
                subject="allergy",
                predicate="status",
                severity="critical",
                prompt_question="Are known drug/food allergies confirmed or explicitly unknown?",
            ),
        ],
        freshness_policies={
            "persistent": FreshnessPolicy(
                claim_nature="persistent", ttl_hours=None, auto_supersede_allowed=False
            ),
            "transient": FreshnessPolicy(
                claim_nature="transient", ttl_hours=12, auto_supersede_allowed=False
            ),
        },
        action_templates=[
            ActionTemplate(
                action_type="clinical_sbar_handoff",
                title="Clinical SBAR Information Handoff",
                description=(
                    "Source-linked clinical information handoff requiring qualified review."
                ),
            )
        ],
        approval_roles={"clinical_sbar_handoff": ["responder", "clinician_reviewer"]},
    )

    def evaluate_domain_rules(self, claims: list[Any]) -> list[dict[str, Any]]:
        """
        Medical safety triggers flag for qualified clinical review.
        Never diagnoses or declares a prescription safe/unsafe autonomously.
        """
        findings: list[dict[str, Any]] = []
        penicillin_allergy_ids: list[str] = []
        beta_lactam_rx_ids: list[str] = []

        for c in claims:
            subj = str(getattr(c, "subject", "")).lower()
            pred = str(getattr(c, "predicate", "")).lower()
            text = claim_value_text(getattr(c, "value", "")).lower()
            cid = str(getattr(c, "id", ""))
            if ("allergy" in subj or "allergy" in pred) and "penicillin" in text:
                penicillin_allergy_ids.append(cid)
            if ("medication" in subj or "prescrib" in pred) and any(
                drug in text for drug in ("amoxicillin", "ampicillin", "penicillin")
            ):
                beta_lactam_rx_ids.append(cid)

        if penicillin_allergy_ids and beta_lactam_rx_ids:
            findings.append(
                {
                    "rule_id": "RULE-SAFE-01",
                    "rule_version": "1.0",
                    "status": "safety_concern",
                    "explanation": (
                        "Potential cross-reactivity safety concern: recorded Penicillin allergy "
                        "alongside beta-lactam prescription (e.g., Amoxicillin). Requires "
                        "qualified clinical review; system does not clear or prescribe."
                    ),
                    "affected_claim_ids": penicillin_allergy_ids + beta_lactam_rx_ids,
                }
            )

        findings.append(
            {
                "rule_id": "RULE-HC-REVIEW-01",
                "rule_version": "1.0",
                "status": "warning",
                "explanation": (
                    "Clinical claims always require qualified human clinician review prior to "
                    "patient handoff."
                ),
                "affected_claim_ids": [],
            }
        )
        return findings

    def compile_payload(
        self,
        claims: list[Any],
        verifications: list[dict[str, Any]],
    ) -> dict[str, Any]:
        context = extract_claim_value(
            claims,
            ("handoff_context", "reported_symptom", "chief_complaint"),
            "Source-linked clinical SBAR handoff awaiting clinician review.",
        )
        return {
            "action_type": "clinical_sbar_handoff",
            "handoff_context": context,
            "clinical_review_required": True,
            "supporting_claim_count": len(claims),
            "requires_human_approval": True,
        }

    def validate_output(self, payload: dict[str, Any]) -> dict[str, Any]:
        return ClinicalSbarPayload.model_validate(payload).model_dump()
