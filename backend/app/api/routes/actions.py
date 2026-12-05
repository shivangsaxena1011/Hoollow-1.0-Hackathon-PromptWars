import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.auth.rbac import ActorContext, get_actor_context, require_roles
from app.database.session import get_db
from app.models.action_proposal import ActionProposal
from app.models.incident import Incident
from app.schemas.eac import (
    AcknowledgeActionRequest,
    ActionProposalOut,
    CompileActionRequest,
    DecideActionRequest,
)
from app.services.eac_service import (
    compile_action_proposal,
    decide_action,
    redact_action_for_actor,
)

router = APIRouter(tags=["actions"])


@router.post(
    "/actions/compile",
    response_model=ActionProposalOut,
    status_code=status.HTTP_201_CREATED,
)
def compile_action(
    body: CompileActionRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> ActionProposal:
    action = compile_action_proposal(db, incident_id=body.incident_id, actor=actor)
    return redact_action_for_actor(action, actor)


@router.get("/incidents/{incident_id}/actions", response_model=list[ActionProposalOut])
def list_actions(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor_context),
) -> list[ActionProposal]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    rows = (
        db.execute(
            select(ActionProposal)
            .options(selectinload(ActionProposal.approvals))
            .where(ActionProposal.incident_id == incident_id)
            .order_by(ActionProposal.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [redact_action_for_actor(row, actor) for row in rows]


@router.post("/actions/{action_id}/approve", response_model=ActionProposalOut)
def approve_or_reject_action(
    action_id: uuid.UUID,
    body: DecideActionRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> ActionProposal:
    action = decide_action(
        db,
        action_id=action_id,
        decision=body.decision,
        rationale=body.rationale,
        actor=actor,
    )
    return redact_action_for_actor(action, actor)


@router.post("/actions/{action_id}/acknowledge", response_model=ActionProposalOut)
def acknowledge_action(
    action_id: uuid.UUID,
    body: AcknowledgeActionRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("responder", "clinician_reviewer")),
) -> ActionProposal:
    action = decide_action(
        db,
        action_id=action_id,
        decision="acknowledged",
        rationale=body.rationale,
        actor=actor,
    )
    return redact_action_for_actor(action, actor)
