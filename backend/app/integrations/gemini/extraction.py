import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from google.genai import types
from pydantic import BaseModel, ConfigDict, Field

from app.config import Settings
from app.integrations.gemini.client import create_gemini_client
from app.integrations.gemini.model_router import get_extraction_model_route
from app.integrations.gemini.prompts import (
    EXTRACTION_SYSTEM_INSTRUCTION,
    PROMPT_VERSION,
    build_media_extraction_prompt,
    wrap_untrusted_text_evidence,
)
from app.schemas.claim import ClaimCreateProposal, ClaimNature, ClaimType, VerificationStatus

logger = logging.getLogger(__name__)


class GeminiSourceLocationWire(BaseModel):
    """Flat wire schema compatible with Gemini's OpenAPI Schema subset."""

    type: Literal["audio", "image", "pdf", "text"]
    start_seconds: float | None = None
    end_seconds: float | None = None
    bbox: list[int] | None = None
    coordinate_space: Literal["pixels", "normalized_1000"] | None = None
    page: int | None = None
    char_start: int | None = None
    char_end: int | None = None


class GeminiClaimWire(BaseModel):
    subject: str
    predicate: str
    value: str
    claim_type: ClaimType
    claim_nature: ClaimNature
    source_location: GeminiSourceLocationWire
    excerpt: str | None = None
    model_confidence: float | None = None
    event_time: datetime | None = None
    observed_at: datetime | None = None


class CandidateRelation(BaseModel):
    from_claim_index: int = Field(ge=0)
    to_claim_index: int = Field(ge=0)
    relation_type: str
    rationale: str


class GeminiExtractionWirePayload(BaseModel):
    reconstructed_intent: str
    claims: list[GeminiClaimWire] = Field(default_factory=list)
    candidate_relations: list[CandidateRelation] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)


class GeminiExtractionPayload(BaseModel):
    """Strict internal extraction contract after validating Gemini wire output."""

    model_config = ConfigDict(extra="forbid")

    reconstructed_intent: str = Field(min_length=1, max_length=1000)
    claims: list[ClaimCreateProposal] = Field(default_factory=list)
    candidate_relations: list[CandidateRelation] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)


class ExtractionExecutionResult(BaseModel):
    payload: GeminiExtractionPayload
    extraction_model: str
    extraction_model_version: str
    prompt_version: str
    extraction_request_id: str
    extracted_at: datetime
    fallback_used: bool
    primary_error: str | None = None


def _wire_to_strict_payload(wire: GeminiExtractionWirePayload) -> GeminiExtractionPayload:
    strict_claims: list[ClaimCreateProposal] = []
    for item in wire.claims:
        loc = item.source_location
        span_dict: dict[str, Any]
        if loc.type == "audio":
            span_dict = {
                "type": "audio",
                "start_seconds": loc.start_seconds if loc.start_seconds is not None else 0.0,
                "end_seconds": loc.end_seconds if loc.end_seconds is not None else 0.1,
            }
        elif loc.type == "image":
            raw_bbox = loc.bbox if loc.bbox and len(loc.bbox) == 4 else [0, 0, 1, 1]
            span_dict = {
                "type": "image",
                "bbox": tuple(raw_bbox),
                "coordinate_space": loc.coordinate_space or "normalized_1000",
            }
        elif loc.type == "pdf":
            span_dict = {
                "type": "pdf",
                "page": loc.page if loc.page is not None else 1,
                "char_start": loc.char_start if loc.char_start is not None else 0,
                "char_end": loc.char_end if loc.char_end is not None else 1,
            }
        else:
            span_dict = {
                "type": "text",
                "char_start": loc.char_start if loc.char_start is not None else 0,
                "char_end": loc.char_end if loc.char_end is not None else 1,
            }

        strict_claims.append(
            ClaimCreateProposal.model_validate(
                {
                    "subject": item.subject[:128],
                    "predicate": item.predicate[:128],
                    "value": item.value,
                    "claim_type": item.claim_type,
                    "claim_nature": item.claim_nature,
                    "verification_status": VerificationStatus.UNVERIFIED,
                    "source_location": span_dict,
                    "excerpt": item.excerpt[:2000] if item.excerpt else None,
                    "model_confidence": item.model_confidence,
                    "event_time": item.event_time,
                    "observed_at": item.observed_at,
                }
            )
        )

    return GeminiExtractionPayload(
        reconstructed_intent=wire.reconstructed_intent[:1000],
        claims=strict_claims,
        candidate_relations=wire.candidate_relations,
        uncertainties=wire.uncertainties,
        missing_information=wire.missing_information,
    )


def extract_from_evidence_bytes(
    *,
    settings: Settings,
    asset_id: str,
    domain_id: str,
    mime_type: str,
    data: bytes,
    extracted_text_cache: dict[str, Any] | None = None,
) -> ExtractionExecutionResult:
    client = create_gemini_client(settings)
    route = get_extraction_model_route(settings)
    request_id = f"ext-{uuid.uuid4().hex[:16]}"

    contents: list[Any]
    if mime_type == "text/plain":
        text_body = (
            extracted_text_cache.get("text", "")
            if extracted_text_cache
            else data.decode("utf-8")
        )
        contents = [wrap_untrusted_text_evidence(asset_id, domain_id, text_body)]
    elif (
        mime_type == "application/pdf"
        and extracted_text_cache
        and "pages" in extracted_text_cache
    ):
        pages_preview = "\n\n".join(
            f"[PAGE {p}]\n{txt}" for p, txt in extracted_text_cache["pages"].items()
        )
        contents = [
            types.Part.from_bytes(data=data, mime_type=mime_type),
            wrap_untrusted_text_evidence(asset_id, domain_id, pages_preview),
        ]
    else:
        contents = [
            types.Part.from_bytes(data=data, mime_type=mime_type),
            build_media_extraction_prompt(asset_id, domain_id, mime_type),
        ]

    config = types.GenerateContentConfig(
        system_instruction=EXTRACTION_SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_schema=GeminiExtractionWirePayload,
        temperature=0.1,
    )

    primary_error: str | None = None
    model_used = route.primary_model
    fallback_used = False

    try:
        response = client.models.generate_content(
            model=route.primary_model,
            contents=contents,
            config=config,
        )
    except Exception as exc:
        primary_error = f"{type(exc).__name__}: {exc}"
        logger.warning(
            "Primary Gemini model %s failed for request_id=%s: %s; trying fallback %s",
            route.primary_model,
            request_id,
            primary_error,
            route.fallback_model,
        )
        model_used = route.fallback_model
        fallback_used = True
        response = client.models.generate_content(
            model=route.fallback_model,
            contents=contents,
            config=config,
        )

    if response.parsed is not None and isinstance(response.parsed, GeminiExtractionWirePayload):
        wire_payload = response.parsed
    elif response.text:
        wire_payload = GeminiExtractionWirePayload.model_validate_json(response.text)
    else:
        raise ValueError("Gemini returned empty structured response")

    strict_payload = _wire_to_strict_payload(wire_payload)

    return ExtractionExecutionResult(
        payload=strict_payload,
        extraction_model=model_used,
        extraction_model_version=model_used.split("/")[-1],
        prompt_version=PROMPT_VERSION,
        extraction_request_id=request_id,
        extracted_at=datetime.now(timezone.utc),
        fallback_used=fallback_used,
        primary_error=primary_error,
    )
