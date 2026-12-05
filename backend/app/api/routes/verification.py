import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.registry import get_adapter
from app.core.auth.rbac import ActorContext, get_actor_context, require_roles
from app.core.verification.engine import evaluate_incident
from app.database.session import get_db
from app.models.evidence_relation import EvidenceRelation
from app.models.incident import Incident
from app.models.information_gap import InformationGap
from app.models.verification import Verification
from app.schemas.eac import ResolveGapRequest, VerificationBundleOut
from app.services.eac_service import (
    _build_snapshots,
    resolve_gap_with_claim,
    verify_incident,
)

router = APIRouter(tags=["verification"])


@router.post("/incidents/{incident_id}/verify", response_model=VerificationBundleOut)
def run_verification(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> VerificationBundleOut:
    return verify_incident(db, incident_id=incident_id, actor=actor)


@router.get("/incidents/{incident_id}/verifications", response_model=VerificationBundleOut)
def get_verifications(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _actor: ActorContext = Depends(get_actor_context),
) -> VerificationBundleOut:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    verifications = db.execute(
        select(Verification).where(Verification.incident_id == incident_id)
    ).scalars().all()
    gaps = db.execute(
        select(InformationGap).where(InformationGap.incident_id == incident_id)
    ).scalars().all()
    relations = db.execute(
        select(EvidenceRelation).where(EvidenceRelation.incident_id == incident_id)
    ).scalars().all()

    adapter = get_adapter(incident.domain_id)
    assets, claims, duplicates = _build_snapshots(db, incident)
    evaluated = evaluate_incident(
        adapter=adapter, assets=assets, claims=claims, duplicate_candidates=duplicates
    )

    return VerificationBundleOut(
        incident_id=incident_id,
        gate_status=evaluated.gate_status,
        blocking_reasons=evaluated.blocking_reasons,
        verifications=verifications,  # type: ignore[arg-type]
        gaps=gaps,  # type: ignore[arg-type]
        relations=relations,  # type: ignore[arg-type]
    )


@router.post(
    "/incidents/{incident_id}/gaps/{gap_id}/resolve",
    response_model=VerificationBundleOut,
)
def resolve_gap(
    incident_id: uuid.UUID,
    gap_id: uuid.UUID,
    body: ResolveGapRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(
        require_roles("citizen", "analyst", "responder", "clinician_reviewer")
    ),
) -> VerificationBundleOut:
    return resolve_gap_with_claim(
        db,
        incident_id=incident_id,
        gap_id=gap_id,
        value_text=body.value_text,
        actor=actor,
    )
