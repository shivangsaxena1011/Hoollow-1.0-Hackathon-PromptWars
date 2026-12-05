import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.audit.chain import append_audit_event
from app.core.auth.rbac import ActorContext, require_roles
from app.core.handoff.qr import issue_qr_token, redeem_qr_token, revoke_qr_token
from app.database.session import get_db
from app.models.action_proposal import ActionProposal
from app.schemas.eac import (
    QRTokenIssueOut,
    QRTokenIssueRequest,
    QRTokenRedeemOut,
    QRTokenRedeemRequest,
)
from app.services.eac_service import redact_action_for_actor

router = APIRouter(tags=["handoff"])


@router.post("/actions/{action_id}/qr-token", response_model=QRTokenIssueOut)
def create_qr_handoff_token(
    action_id: uuid.UUID,
    body: QRTokenIssueRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> QRTokenIssueOut:
    action = db.get(ActionProposal, action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Action proposal not found."
        )
    token, record = issue_qr_token(
        db,
        action=action,
        issued_to_role=body.issued_to_role,
        ttl_minutes=body.ttl_minutes,
    )
    append_audit_event(
        db,
        incident_id=action.incident_id,
        event_type="qr_token_issued",
        actor_id=actor.actor_id,
        payload={
            "jti": str(record.jti),
            "action_id": str(action.id),
            "issued_to_role": record.issued_to_role,
        },
    )
    db.commit()
    return QRTokenIssueOut(
        jti=record.jti,
        action_id=record.action_id,
        issued_to_role=record.issued_to_role,
        expires_at=record.expires_at,
        token=token,
    )


@router.post("/handoff/redeem", response_model=QRTokenRedeemOut)
def redeem_handoff_qr(
    body: QRTokenRedeemRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> QRTokenRedeemOut:
    record, action = redeem_qr_token(
        db,
        token=body.token,
        actor_id=actor.actor_id,
        actor_role=actor.actor_role,
    )
    append_audit_event(
        db,
        incident_id=action.incident_id,
        event_type="qr_token_redeemed",
        actor_id=actor.actor_id,
        payload={"jti": str(record.jti), "action_id": str(action.id)},
    )
    db.commit()
    db.refresh(action)
    redacted = redact_action_for_actor(action, actor)
    return QRTokenRedeemOut(
        jti=record.jti,
        action_id=action.id,
        redeemed_by=actor.actor_id,
        redeemed_at=record.redeemed_at,  # type: ignore[arg-type]
        action=redacted,  # type: ignore[arg-type]
    )


@router.post("/handoff/{jti}/revoke", status_code=status.HTTP_200_OK)
def revoke_handoff_qr(
    jti: uuid.UUID,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> dict[str, str]:
    record = revoke_qr_token(db, jti=jti)
    action = db.get(ActionProposal, record.action_id)
    append_audit_event(
        db,
        incident_id=action.incident_id if action else None,
        event_type="qr_token_revoked",
        actor_id=actor.actor_id,
        payload={"jti": str(record.jti)},
    )
    db.commit()
    return {"jti": str(record.jti), "status": "revoked"}
