from fastapi import APIRouter, Depends

from app.adapters import get_adapter_registry
from app.config import Settings, get_settings
from app.database.session import check_database_health

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health_check(settings: Settings = Depends(get_settings)) -> dict:
    registry = get_adapter_registry()
    db_ok = check_database_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "database_connected": db_ok,
        "gemini_configured": settings.gemini_configured,
        "gemini_primary_model": settings.gemini_primary_model,
        "registered_domains": [d.domain_id for d in registry.list_domains()],
    }


@router.get("/database")
def database_health() -> dict:
    ok = check_database_health()
    return {"database_connected": ok}
