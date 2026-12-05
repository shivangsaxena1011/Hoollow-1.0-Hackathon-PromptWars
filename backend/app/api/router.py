from fastapi import APIRouter

from app.api.routes import (
    actions,
    audit,
    demo,
    evidence,
    extraction,
    graph_timeline,
    handoff,
    health,
    incidents,
    simulations,
    verification,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(incidents.router)
api_router.include_router(evidence.router)
api_router.include_router(extraction.router)
api_router.include_router(verification.router)
api_router.include_router(graph_timeline.router)
api_router.include_router(simulations.router)
api_router.include_router(actions.router)
api_router.include_router(audit.router)
api_router.include_router(handoff.router)
api_router.include_router(demo.router)
