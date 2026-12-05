from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.provenance import SourceLocation


class ClaimType(str, Enum):
    REPORTED = "reported"
    OBSERVED = "observed"
    INFERRED = "inferred"
    VERIFIED_EXTERNAL = "verified_external"


class ClaimNature(str, Enum):
    PERSISTENT = "persistent"
    TRANSIENT = "transient"
    POINT_IN_TIME = "point_in_time"


class VerificationStatus(str, Enum):
    UNVERIFIED = "unverified"
    CORROBORATED = "corroborated"
    CONFLICTED = "conflicted"
    STALE = "stale"
    SUPERSEDED = "superseded"
    VERIFIED = "verified"
    DISPROVED = "disproved"


class ProvenanceStatus(str, Enum):
    RESOLVED = "resolved"
    PROVENANCE_UNRESOLVED = "provenance_unresolved"


class ClaimCreateProposal(BaseModel):
    """Strict schema for claims proposed by Gemini or an extraction pipeline.

    Gemini is never permitted to propose `verified` or `disproved` statuses.
    """

    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=1, max_length=128)
    predicate: str = Field(min_length=1, max_length=128)
    value: Any
    claim_type: ClaimType
    claim_nature: ClaimNature
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    source_location: SourceLocation
    excerpt: str | None = Field(default=None, max_length=2000)
    model_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    event_time: datetime | None = None
    observed_at: datetime | None = None

    @field_validator("verification_status")
    @classmethod
    def forbid_verified_from_extraction(cls, value: VerificationStatus) -> VerificationStatus:
        if value in {VerificationStatus.VERIFIED, VerificationStatus.DISPROVED}:
            raise ValueError(
                "Extraction proposals cannot assign 'verified' or 'disproved' status"
            )
        return value

    @field_validator("value")
    @classmethod
    def forbid_empty_none_value(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Claim value cannot be null")
        return value


class ClaimSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    asset_id: UUID
    source_location: dict[str, Any]
    excerpt: str | None
    provenance_validation_status: str
    created_at: datetime


class ClaimRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    subject: str
    predicate: str
    value: Any
    claim_type: ClaimType
    claim_nature: ClaimNature
    provenance_status: ProvenanceStatus
    verification_status: VerificationStatus
    model_confidence: float | None
    extraction_model: str
    extraction_model_version: str
    prompt_version: str
    extraction_request_id: str
    extracted_at: datetime
    event_time: datetime | None
    observed_at: datetime | None
    created_at: datetime
    sources: list[ClaimSourceRead] = []
