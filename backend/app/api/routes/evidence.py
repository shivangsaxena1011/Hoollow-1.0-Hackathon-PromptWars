from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.models.evidence import EvidenceAsset
from app.schemas.evidence import EvidenceAssetRead
from app.services.evidence_service import EvidenceIngestionError, ingest_evidence_file

router = APIRouter(prefix="/evidence", tags=["evidence"])


@router.post("/upload", response_model=EvidenceAssetRead, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    incident_id: UUID = Form(...),
    captured_at: datetime | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EvidenceAsset:
    data = await file.read(settings.max_file_size_bytes + 1)
    try:
        return ingest_evidence_file(
            db=db,
            settings=settings,
            incident_id=incident_id,
            raw_filename=file.filename or "",
            declared_mime_type=file.content_type or "",
            data=data,
            captured_at=captured_at,
        )
    except EvidenceIngestionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{evidence_id}", response_model=EvidenceAssetRead)
def get_evidence(evidence_id: UUID, db: Session = Depends(get_db)) -> EvidenceAsset:
    asset = db.get(EvidenceAsset, evidence_id)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Evidence asset not found"
        )
    return asset
