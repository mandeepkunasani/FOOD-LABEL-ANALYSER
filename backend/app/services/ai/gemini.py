"""Google Gemini provider (google-genai SDK).

* Label analysis: one multimodal call that reads the photo (acts as OCR) and returns JSON matching
  LabelAnalysis via `response_schema`, so the output is always parseable.
* Chat: streamed text generation with the scan's analysis as system context.
* If the configured model isn't available for the key (404), the next model in GEMINI_FALLBACK_MODELS is tried.
"""
import asyncio
import logging
from collections.abc import AsyncIterator

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from .base import AIError, AnalysisResult, ChatTurn
from .prompts import ANALYSIS_SYSTEM, ANALYSIS_USER_IMAGE, ANALYSIS_USER_TEXT
from .schema import LabelAnalysis

log = logging.getLogger("foodde.ai")


def _map_error(e: Exception) -> AIError:
    if isinstance(e, errors.APIError):
        code = getattr(e, "code", None)
        msg = (getattr(e, "message", None) or str(e))[:200]
        if code == 429:
            return AIError("The AI service is busy or your Gemini quota is used up. Please try again shortly.", 429, "AI_RATE_LIMITED")
        if code in (401, 403) or "API key" in msg:
            return AIError("The Gemini API key is invalid or lacks permission. Check GEMINI_API_KEY on the server.", 502, "AI_AUTH")
        if code == 400 and "location" in msg.lower():
            return AIError("Gemini isn't available in the server's region.", 502, "AI_REGION")
        if code is not None and code >= 500:
            return AIError("The AI service had a temporary problem. Please try again.", 503, "AI_UNAVAILABLE")
        return AIError(f"AI request failed: {msg}", 502, "AI_ERROR")
    if isinstance(e, asyncio.TimeoutError):
        return AIError("The AI took too long to respond. Please try again.", 504, "AI_TIMEOUT")
    return AIError("Unexpected AI error. Please try again.", 502, "AI_ERROR")


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, models: list[str], timeout: int = 60, client: genai.Client | None = None):
        self.client = client or genai.Client(api_key=api_key)
        self.models = models
        self.timeout = timeout

    def _analysis_config(self) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=ANALYSIS_SYSTEM,
            response_mime_type="application/json",
            response_schema=LabelAnalysis,
            temperature=0.2,
        )

    async def _generate_analysis(self, contents: list) -> AnalysisResult:
        last: Exception | None = None
        for model in self.models:
            for attempt in range(2):  # one retry if the JSON fails validation
                try:
                    resp = await asyncio.wait_for(
                        self.client.aio.models.generate_content(model=model, contents=contents, config=self._analysis_config()),
                        timeout=self.timeout,
                    )
                    parsed = resp.parsed
                    if isinstance(parsed, LabelAnalysis):
                        return AnalysisResult(parsed, model)
                    if resp.text:
                        return AnalysisResult(LabelAnalysis.model_validate_json(resp.text), model)
                    raise AIError("The AI returned an empty response (the image may have been blocked).", 422, "AI_EMPTY")
                except ValidationError as e:
                    last = e
                    log.warning("Gemini JSON failed validation (model=%s attempt=%s): %s", model, attempt, e)
                    continue
                except errors.APIError as e:
                    if getattr(e, "code", None) == 404:  # model not available -> try the next one
                        log.warning("Gemini model %s unavailable, trying fallback", model)
                        last = e
                        break
                    raise _map_error(e) from e
                except AIError:
                    raise
                except Exception as e:  # timeouts, network
                    raise _map_error(e) from e
        if isinstance(last, ValidationError):
            raise AIError("The AI response couldn't be understood. Please try again.", 502, "AI_BAD_OUTPUT")
        raise AIError("None of the configured Gemini models are available for this API key.", 502, "AI_NO_MODEL")

    async def analyse_image(self, image: bytes, mime_type: str, hint: str | None) -> AnalysisResult:
        prompt = ANALYSIS_USER_IMAGE.format(hint=f"Product name hint from the user: {hint}" if hint else "")
        return await self._generate_analysis([types.Part.from_bytes(data=image, mime_type=mime_type), prompt])

    async def analyse_text(self, text: str, hint: str | None) -> AnalysisResult:
        prompt = ANALYSIS_USER_TEXT.format(text=text, hint=f"Product name hint from the user: {hint}" if hint else "")
        return await self._generate_analysis([prompt])

    async def chat_stream(self, system: str, history: list[ChatTurn], message: str) -> AsyncIterator[str]:
        contents = [
            types.Content(role="user" if t.role == "user" else "model", parts=[types.Part.from_text(text=t.content)])
            for t in history
        ]
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))
        config = types.GenerateContentConfig(system_instruction=system, temperature=0.4)
        last: Exception | None = None
        for model in self.models:
            try:
                stream = await asyncio.wait_for(
                    self.client.aio.models.generate_content_stream(model=model, contents=contents, config=config),
                    timeout=self.timeout,
                )
                async for chunk in stream:
                    if chunk.text:
                        yield chunk.text
                return
            except errors.APIError as e:
                if getattr(e, "code", None) == 404:
                    last = e
                    continue
                raise _map_error(e) from e
            except Exception as e:
                raise _map_error(e) from e
        raise _map_error(last) if last else AIError("No Gemini model available", 502, "AI_NO_MODEL")
