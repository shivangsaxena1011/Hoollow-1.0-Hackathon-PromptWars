import pytest
from pydantic import ValidationError

from app.schemas.claim import (
    ClaimCreateProposal,
    ClaimNature,
    ClaimType,
    VerificationStatus,
)
from app.schemas.provenance import TextSpan


def test_valid_claim_proposal_accepted():
    claim = ClaimCreateProposal(
        subject="water_pipeline",
        predicate="reported_as",
        value="damaged",
        claim_type=ClaimType.REPORTED,
        claim_nature=ClaimNature.TRANSIENT,
        source_location=TextSpan(type="text", char_start=0, char_end=25),
        excerpt="water pipeline is damaged",
        model_confidence=0.82,
    )
    assert claim.verification_status == VerificationStatus.UNVERIFIED


def test_invalid_claim_type_rejected():
    with pytest.raises(ValidationError):
        ClaimCreateProposal(
            subject="water_pipeline",
            predicate="reported_as",
            value="damaged",
            claim_type="hallucinated_type",  # type: ignore[arg-type]
            claim_nature=ClaimNature.TRANSIENT,
            source_location=TextSpan(type="text", char_start=0, char_end=10),
        )


def test_invalid_claim_nature_rejected():
    with pytest.raises(ValidationError):
        ClaimCreateProposal(
            subject="water_pipeline",
            predicate="reported_as",
            value="damaged",
            claim_type=ClaimType.REPORTED,
            claim_nature="permanent_forever",  # type: ignore[arg-type]
            source_location=TextSpan(type="text", char_start=0, char_end=10),
        )


def test_gemini_proposed_verified_or_disproved_rejected():
    for forbidden in (VerificationStatus.VERIFIED, VerificationStatus.DISPROVED):
        with pytest.raises(ValidationError, match="cannot assign"):
            ClaimCreateProposal(
                subject="water_pipeline",
                predicate="reported_as",
                value="damaged",
                claim_type=ClaimType.REPORTED,
                claim_nature=ClaimNature.TRANSIENT,
                verification_status=forbidden,
                source_location=TextSpan(type="text", char_start=0, char_end=10),
            )


def test_missing_source_location_rejected():
    with pytest.raises(ValidationError):
        ClaimCreateProposal(  # type: ignore[call-arg]
            subject="water_pipeline",
            predicate="reported_as",
            value="damaged",
            claim_type=ClaimType.REPORTED,
            claim_nature=ClaimNature.TRANSIENT,
        )
