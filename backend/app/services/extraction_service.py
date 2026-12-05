from uuid import UUID

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.storage.local import LocalEvidenceStorage
from app.integrations.gemini.extraction import extract_from_evidence_bytes
from app.models.claim import Claim
from app.models.claim_source import ClaimSource
from app.models.evidence import EvidenceAsset
from app.models.incident import Incident
from app.schemas.claim import VerificationStatus
from app.services.provenance_service import validate_claim_provenance


class ExtractionServiceError(ValueError):
    """Raised when extraction cannot proceed."""


def run_extraction_for_asset(
    *,
    db: Session,
    settings: Settings,
    incident_id: UUID,
    asset_id: UUID,
) -> tuple[str, list[Claim]]:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise ExtractionServiceError(f"Incident {incident_id} not found")

    asset = db.get(EvidenceAsset, asset_id)
    if asset is None or asset.incident_id != incident_id:
        raise ExtractionServiceError(f"EvidenceAsset {asset_id} not found for incident")

    if (
        asset.integrity_status != "valid"
        or asset.processing_status not in {"validated", "processed"}
    ):
        raise ExtractionServiceError(
            f"Asset {asset_id} is not eligible for extraction "
            f"(integrity={asset.integrity_status}, processing={asset.processing_status})"
        )

    storage = LocalEvidenceStorage(settings.storage_root)
    file_path = storage.get_validated_path(asset.storage_key)
    data = file_path.read_bytes()

    result = extract_from_evidence_bytes(
        settings=settings,
        asset_id=str(asset.id),
        domain_id=incident.domain_id,
        mime_type=asset.detected_mime_type,
        data=data,
        extracted_text_cache=asset.extracted_text_cache,
    )

    created_claims: list[Claim] = []
    for proposal in result.payload.claims:
        prov = validate_claim_provenance(asset, proposal.source_location)
        excerpt = prov.verified_excerpt if prov.verified_excerpt is not None else proposal.excerpt

        claim = Claim(
            incident_id=incident.id,
            subject=proposal.subject,
            predicate=proposal.predicate,
            value=proposal.value,
            claim_type=proposal.claim_type.value,
            claim_nature=proposal.claim_nature.value,
            provenance_status=prov.status.value,
            verification_status=VerificationStatus.UNVERIFIED.value,
            model_confidence=proposal.model_confidence,
            extraction_model=result.extraction_model,
            extraction_model_version=result.extraction_model_version,
            prompt_version=result.prompt_version,
            extraction_request_id=result.extraction_request_id,
            extracted_at=result.extracted_at,
            event_time=proposal.event_time,
            observed_at=proposal.observed_at,
        )
        db.add(claim)
        db.flush()

        source = ClaimSource(
            claim_id=claim.id,
            asset_id=asset.id,
            source_location=proposal.source_location.model_dump(),
            excerpt=excerpt,
            provenance_validation_status=prov.status.value,
        )
        db.add(source)
        created_claims.append(claim)

    asset.processing_status = "processed"
    db.commit()
    for claim in created_claims:
        db.refresh(claim)

    return result.payload.reconstructed_intent, created_claims
