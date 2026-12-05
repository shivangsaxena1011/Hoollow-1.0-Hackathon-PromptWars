from dataclasses import dataclass
from typing import Any

from app.schemas.claim import ProvenanceStatus
from app.schemas.provenance import AudioSpan, ImageSpan, PdfSpan, SourceLocation, TextSpan


@dataclass(frozen=True)
class ProvenanceValidationResult:
    status: ProvenanceStatus
    reason: str | None = None
    verified_excerpt: str | None = None


def validate_span_against_asset(
    *,
    span: SourceLocation,
    media_duration_sec: float | None = None,
    image_width: int | None = None,
    image_height: int | None = None,
    page_count: int | None = None,
    extracted_text_cache: dict[str, Any] | None = None,
) -> ProvenanceValidationResult:
    if isinstance(span, AudioSpan):
        if media_duration_sec is None:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason="Asset is missing media_duration_sec metadata",
            )
        if span.end_seconds > media_duration_sec:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason=(
                    f"Audio end_seconds ({span.end_seconds}) exceeds "
                    f"media_duration_sec ({media_duration_sec})"
                ),
            )
        return ProvenanceValidationResult(status=ProvenanceStatus.RESOLVED)

    if isinstance(span, ImageSpan):
        if image_width is None or image_height is None:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason="Asset is missing image dimensions",
            )
        x1, y1, x2, y2 = span.bbox
        if span.coordinate_space == "pixels":
            if x2 > image_width or y2 > image_height:
                return ProvenanceValidationResult(
                    status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                    reason=(
                        f"Image pixel bbox {span.bbox} exceeds "
                        f"dimensions ({image_width}x{image_height})"
                    ),
                )
        elif span.coordinate_space == "normalized_1000":
            if x2 > 1000 or y2 > 1000:
                return ProvenanceValidationResult(
                    status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                    reason=f"Normalized bbox {span.bbox} exceeds 1000",
                )
        return ProvenanceValidationResult(status=ProvenanceStatus.RESOLVED)

    if isinstance(span, PdfSpan):
        if page_count is None or not extracted_text_cache or "pages" not in extracted_text_cache:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason="Asset is missing PDF page count or extracted_text_cache",
            )
        if span.page > page_count:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason=f"PDF page {span.page} exceeds page_count {page_count}",
            )
        page_text = extracted_text_cache["pages"].get(str(span.page))
        if page_text is None:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason=f"Extracted text missing for PDF page {span.page}",
            )
        if span.char_end > len(page_text):
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason=(
                    f"PDF char_end ({span.char_end}) exceeds page {span.page} "
                    f"text length ({len(page_text)})"
                ),
            )
        return ProvenanceValidationResult(
            status=ProvenanceStatus.RESOLVED,
            verified_excerpt=page_text[span.char_start : span.char_end],
        )

    if isinstance(span, TextSpan):
        if not extracted_text_cache or "text" not in extracted_text_cache:
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason="Asset is missing stored text cache",
            )
        stored_text = extracted_text_cache["text"]
        if span.char_end > len(stored_text):
            return ProvenanceValidationResult(
                status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
                reason=(
                    f"Text char_end ({span.char_end}) exceeds stored text length "
                    f"({len(stored_text)})"
                ),
            )
        return ProvenanceValidationResult(
            status=ProvenanceStatus.RESOLVED,
            verified_excerpt=stored_text[span.char_start : span.char_end],
        )

    return ProvenanceValidationResult(
        status=ProvenanceStatus.PROVENANCE_UNRESOLVED,
        reason="Unsupported source_location type",
    )
