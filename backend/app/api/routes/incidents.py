from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.adapters import get_adapter_registry
from app.config import Settings, get_settings
from app.core.audit.chain import append_audit_event
from app.core.auth.rbac import ActorContext, get_actor_context
from app.database.session import get_db
from app.integrations.gemini.client import GeminiConfigError
from app.models.claim import Claim
from app.models.evidence import EvidenceAsset
from app.models.incident import Incident
from app.schemas.claim import ClaimRead
from app.schemas.evidence import EvidenceAssetRead
from app.schemas.incident import IncidentCreate, IncidentRead
from app.services.evidence_service import EvidenceIngestionError, ingest_evidence_file
from app.services.extraction_service import ExtractionServiceError, run_extraction_for_asset

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.post("", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor_context),
) -> Incident:
    registry = get_adapter_registry()
    if not registry.validate_domain(payload.domain_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported domain_id: '{payload.domain_id}'",
        )
    incident = Incident(
        domain_id=payload.domain_id,
        title=payload.title,
        description=payload.description,
        status="open",
        is_synthetic_demo=payload.is_synthetic_demo,
    )
    db.add(incident)
    db.flush()
    append_audit_event(
        db,
        incident_id=incident.id,
        event_type="incident_created",
        actor_id=actor.actor_id,
        payload={"domain_id": incident.domain_id, "title": incident.title},
    )
    db.commit()
    db.refresh(incident)
    return incident


@router.get("", response_model=list[IncidentRead])
def list_incidents(db: Session = Depends(get_db)) -> list[Incident]:
    return list(db.scalars(select(Incident).order_by(Incident.created_at.desc())).all())


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(incident_id: UUID, db: Session = Depends(get_db)) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return incident


@router.get("/{incident_id}/evidence", response_model=list[EvidenceAssetRead])
def list_incident_evidence(
    incident_id: UUID, db: Session = Depends(get_db)
) -> list[EvidenceAsset]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return list(
        db.scalars(
            select(EvidenceAsset)
            .where(EvidenceAsset.incident_id == incident_id)
            .order_by(EvidenceAsset.uploaded_at.desc())
        ).all()
    )


@router.post(
    "/{incident_id}/evidence",
    response_model=EvidenceAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_incident_evidence(
    incident_id: UUID,
    captured_at: datetime | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: ActorContext = Depends(get_actor_context),
) -> EvidenceAsset:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    data = await file.read(settings.max_file_size_bytes + 1)
    try:
        asset = ingest_evidence_file(
            db=db,
            settings=settings,
            incident_id=incident_id,
            raw_filename=file.filename or "",
            declared_mime_type=file.content_type or "",
            data=data,
            captured_at=captured_at,
        )
        append_audit_event(
            db,
            incident_id=incident_id,
            event_type="evidence_uploaded",
            actor_id=actor.actor_id,
            payload={"asset_id": str(asset.id), "sha256": asset.sha256},
        )
        db.commit()
        db.refresh(asset)
        return asset
    except EvidenceIngestionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{incident_id}/claims", response_model=list[ClaimRead])
def list_incident_claims(incident_id: UUID, db: Session = Depends(get_db)) -> list[Claim]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return list(
        db.scalars(
            select(Claim)
            .options(selectinload(Claim.sources))
            .where(Claim.incident_id == incident_id)
            .order_by(Claim.created_at.asc())
        ).all()
    )


@router.post("/{incident_id}/extract", response_model=list[ClaimRead])
def extract_incident_claims(
    incident_id: UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: ActorContext = Depends(get_actor_context),
) -> list[Claim]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    assets = list(
        db.scalars(
            select(EvidenceAsset)
            .where(
                EvidenceAsset.incident_id == incident_id,
                EvidenceAsset.integrity_status == "valid",
                EvidenceAsset.processing_status == "validated",
            )
            .order_by(EvidenceAsset.uploaded_at.asc())
        ).all()
    )
    if not assets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No unextracted validated evidence assets found for this incident.",
        )
    extracted_all: list[Claim] = []
    try:
        for asset in assets:
            _intent, claims = run_extraction_for_asset(
                db=db,
                settings=settings,
                incident_id=incident_id,
                asset_id=asset.id,
            )
            extracted_all.extend(claims)
    except GeminiConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except ExtractionServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    append_audit_event(
        db,
        incident_id=incident_id,
        event_type="claims_extracted",
        actor_id=actor.actor_id,
        payload={"assets_processed": len(assets), "claims_created": len(extracted_all)},
    )
    db.commit()
    return list(
        db.scalars(
            select(Claim)
            .options(selectinload(Claim.sources))
            .where(Claim.id.in_([c.id for c in extracted_all]))
        ).all()
    )
