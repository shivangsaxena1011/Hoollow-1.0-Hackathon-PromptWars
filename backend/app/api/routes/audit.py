import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth.rbac import ActorContext, get_actor_context
from app.database.session import get_db
from app.schemas.eac import AuditHistoryOut
from app.services.eac_service import get_audit_history

router = APIRouter(tags=["audit"])


@router.get("/incidents/{incident_id}/audit", response_model=AuditHistoryOut)
def list_incident_audit(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _actor: ActorContext = Depends(get_actor_context),
) -> AuditHistoryOut:
    return get_audit_history(db, incident_id=incident_id)
