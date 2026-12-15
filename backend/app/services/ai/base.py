from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol

from .schema import LabelAnalysis


class AIError(Exception):
    """Raised for AI failures; status/code map to an HTTP response."""

    def __init__(self, message: str, status: int = 502, code: str = "AI_ERROR"):
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass
class AnalysisResult:
    analysis: LabelAnalysis
    model: str


@dataclass
class ChatTurn:
    role: str  # "user" | "assistant"
    content: str


class AIProvider(Protocol):
    name: str

    async def analyse_image(self, image: bytes, mime_type: str, hint: str | None) -> AnalysisResult: ...

    async def analyse_text(self, text: str, hint: str | None) -> AnalysisResult: ...

    def chat_stream(self, system: str, history: list[ChatTurn], message: str) -> AsyncIterator[str]: ...
