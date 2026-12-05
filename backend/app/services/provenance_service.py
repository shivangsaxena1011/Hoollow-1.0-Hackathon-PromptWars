from app.core.provenance.validator import (
    ProvenanceValidationResult,
    validate_span_against_asset,
)
from app.models.evidence import EvidenceAsset
from app.schemas.provenance import SourceLocation


def validate_claim_provenance(
    asset: EvidenceAsset,
    span: SourceLocation,
) -> ProvenanceValidationResult:
    return validate_span_against_asset(
        span=span,
        media_duration_sec=asset.media_duration_sec,
        image_width=asset.image_width,
        image_height=asset.image_height,
        page_count=asset.page_count,
        extracted_text_cache=asset.extracted_text_cache,
    )
