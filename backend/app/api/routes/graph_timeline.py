import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth.rbac import ActorContext, get_actor_context
from app.database.session import get_db
from app.models.event import Event
from app.models.incident import Incident
from app.schemas.eac import EvidenceGraphOut, TimelineEventOut
from app.services.eac_service import build_evidence_graph

router = APIRouter(tags=["graph-timeline"])


@router.get("/incidents/{incident_id}/graph", response_model=EvidenceGraphOut)
def get_evidence_graph(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _actor: ActorContext = Depends(get_actor_context),
) -> EvidenceGraphOut:
    return build_evidence_graph(db, incident_id=incident_id)


@router.get("/incidents/{incident_id}/timeline", response_model=list[TimelineEventOut])
def get_incident_timeline(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _actor: ActorContext = Depends(get_actor_context),
) -> list[Event]:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return list(
        db.execute(
            select(Event)
            .where(Event.incident_id == incident_id)
            .order_by(Event.event_time.asc().nulls_last(), Event.recorded_at.asc())
        )
        .scalars()
        .all()
    )
