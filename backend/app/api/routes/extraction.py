from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.integrations.gemini.client import GeminiConfigError
from app.schemas.claim import ClaimRead
from app.services.extraction_service import ExtractionServiceError, run_extraction_for_asset

router = APIRouter(prefix="/extract", tags=["extraction"])


class ExtractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: UUID
    asset_id: UUID


class ExtractResponse(BaseModel):
    reconstructed_intent: str
    claims: list[ClaimRead]


@router.post("", response_model=ExtractResponse)
def extract_claims(
    payload: ExtractRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ExtractResponse:
    try:
        intent, claims = run_extraction_for_asset(
            db=db,
            settings=settings,
            incident_id=payload.incident_id,
            asset_id=payload.asset_id,
        )
        return ExtractResponse(
            reconstructed_intent=intent,
            claims=[ClaimRead.model_validate(c) for c in claims],
        )
    except GeminiConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ExtractionServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
