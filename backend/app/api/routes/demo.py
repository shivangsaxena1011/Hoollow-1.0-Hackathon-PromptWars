from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit.chain import verify_audit_chain
from app.core.auth.rbac import ActorContext, get_actor_context
from app.database.session import get_db
from app.models.action_proposal import ActionProposal
from app.models.claim import Claim
from app.models.incident import Incident
from app.models.information_gap import InformationGap
from app.schemas.eac import OverviewOut
from app.schemas.incident import IncidentRead
from app.services.demo_service import seed_demo_scenario

router = APIRouter(tags=["overview-demo"])


@router.get("/overview", response_model=OverviewOut)
def get_overview(
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor_context),
) -> OverviewOut:
    total_incidents = db.execute(select(func.count(Incident.id))).scalar_one()
    open_incidents = db.execute(
        select(func.count(Incident.id)).where(Incident.status == "open")
    ).scalar_one()
    conflicted_claims = db.execute(
        select(func.count(Claim.id)).where(Claim.verification_status == "conflicted")
    ).scalar_one()
    unresolved_gaps = db.execute(
        select(func.count(InformationGap.id)).where(InformationGap.resolved.is_(False))
    ).scalar_one()
    pending_approvals = db.execute(
        select(func.count(ActionProposal.id)).where(
            ActionProposal.gate_status == "ready_for_approval"
        )
    ).scalar_one()
    chain = verify_audit_chain(db)

    return OverviewOut(
        auth_mode=actor.auth_mode,
        total_incidents=int(total_incidents),
        open_incidents=int(open_incidents),
        conflicted_claims=int(conflicted_claims),
        unresolved_gaps=int(unresolved_gaps),
        pending_approvals=int(pending_approvals),
        audit_chain_valid=chain.valid,
        external_integrations_status={
            "municipal_311_api": "not_connected_synthetic_handoff_only",
            "hospital_ehr_fhir": "not_connected_synthetic_handoff_only",
            "emergency_cad_dispatch": "not_connected_synthetic_handoff_only",
        },
    )


@router.post(
    "/demo/seed/{scenario}",
    response_model=IncidentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_demo_incident(
    scenario: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor_context),
) -> Incident:
    return seed_demo_scenario(db, scenario=scenario, actor=actor)
