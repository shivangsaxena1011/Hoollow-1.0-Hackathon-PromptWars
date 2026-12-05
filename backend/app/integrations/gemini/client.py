from google import genai

from app.config import Settings


class GeminiConfigError(RuntimeError):
    """Raised when Gemini API credentials are missing or invalid."""


def create_gemini_client(settings: Settings) -> genai.Client:
    if not settings.gemini_configured:
        raise GeminiConfigError(
            "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in your environment."
        )
    return genai.Client(api_key=settings.gemini_api_key)
