from functools import lru_cache

from ...config import get_settings
from .base import AIError, AIProvider, AnalysisResult, ChatTurn


@lru_cache
def get_provider() -> AIProvider:
    s = get_settings()
    if s.ai_provider == "fake":
        from .fake import FakeProvider

        return FakeProvider()
    from .gemini import GeminiProvider

    return GeminiProvider(api_key=s.gemini_api_key, models=s.gemini_models, timeout=s.ai_timeout_seconds)


__all__ = ["AIError", "AIProvider", "AnalysisResult", "ChatTurn", "get_provider"]
