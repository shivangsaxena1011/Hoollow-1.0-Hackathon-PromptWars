from dataclasses import dataclass

from app.config import Settings


@dataclass(frozen=True)
class ModelRoute:
    primary_model: str
    fallback_model: str


def get_extraction_model_route(settings: Settings) -> ModelRoute:
    return ModelRoute(
        primary_model=settings.gemini_primary_model,
        fallback_model=settings.gemini_fallback_model,
    )
