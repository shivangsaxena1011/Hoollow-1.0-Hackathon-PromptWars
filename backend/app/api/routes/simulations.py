import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth.rbac import ActorContext, InMemoryRateLimiter, get_actor_context, require_roles
from app.database.session import get_db
from app.models.incident import Incident
from app.models.simulation import Simulation
from app.schemas.eac import SimulationOut, SimulationRunRequest
from app.services.eac_service import run_simulation_for_incident

router = APIRouter(tags=["simulations"])
_sim_limiter = InMemoryRateLimiter(max_requests=30, window_seconds=60)


@router.post("/simulations", response_model=SimulationOut, status_code=status.HTTP_201_CREATED)
def create_simulation(
    body: SimulationRunRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_roles("analyst", "responder", "clinician_reviewer")),
) -> Simulation:
    _sim_limiter.check(actor.actor_id)
    return run_simulation_for_incident(
        db,
        incident_id=body.incident_id,
        assumptions=body.assumptions,
        actor=actor,
    )


@router.get("/incidents/{incident_id}/simulations", response_model=list[SimulationOut])
def list_simulations(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _actor: ActorContext = Depends(get_actor_context),
) -> list[Simulation]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return list(
        db.execute(
            select(Simulation)
            .where(Simulation.incident_id == incident_id)
            .order_by(Simulation.created_at.desc())
        )
        .scalars()
        .all()
    )
