"""The real Gemini provider, driven by a mocked google-genai client (no network)."""
import asyncio
from types import SimpleNamespace

import pytest
from google.genai import errors

from app.services.ai.base import AIError
from app.services.ai.fake import fake_analysis
from app.services.ai.gemini import GeminiProvider
from app.services.ai.schema import LabelAnalysis

SAMPLE = fake_analysis("Ingredients: sugar, cocoa, milk", "Choco")


class FakeModels:
    def __init__(self, behaviours):
        self.behaviours = list(behaviours)
        self.calls = []

    async def generate_content(self, *, model, contents, config):
        self.calls.append(SimpleNamespace(model=model, contents=contents, config=config))
        b = self.behaviours.pop(0)
        if isinstance(b, Exception):
            raise b
        return b

    async def generate_content_stream(self, *, model, contents, config):
        self.calls.append(SimpleNamespace(model=model, contents=contents, config=config))

        async def gen():
            for t in ["Hello ", "there"]:
                yield SimpleNamespace(text=t)

        return gen()


def provider(behaviours, models=("m1", "m2")):
    fm = FakeModels(behaviours)
    client = SimpleNamespace(aio=SimpleNamespace(models=fm))
    return GeminiProvider(api_key="x", models=list(models), client=client), fm


def api_error(code, msg="err"):
    return errors.APIError(code, {"error": {"code": code, "message": msg, "status": "X"}})


def run(coro):
    return asyncio.run(coro)


def test_requests_structured_json_with_schema_and_image():
    p, fm = provider([SimpleNamespace(parsed=SAMPLE, text=None)])
    res = run(p.analyse_image(b"\xff\xd8\xff...", "image/jpeg", "Choco"))
    assert isinstance(res.analysis, LabelAnalysis) and res.model == "m1"
    cfg = fm.calls[0].config
    assert cfg.response_mime_type == "application/json" and cfg.response_schema is LabelAnalysis
    part = fm.calls[0].contents[0]
    assert part.inline_data.mime_type == "image/jpeg"


def test_falls_back_when_model_unavailable():
    p, fm = provider([api_error(404, "model not found"), SimpleNamespace(parsed=SAMPLE, text=None)])
    res = run(p.analyse_text("Ingredients: sugar", None))
    assert res.model == "m2" and [c.model for c in fm.calls] == ["m1", "m2"]


def test_retries_invalid_json_once_then_uses_text():
    good_json = SAMPLE.model_dump_json()
    p, _ = provider([SimpleNamespace(parsed=None, text='{"bad": true}'), SimpleNamespace(parsed=None, text=good_json)])
    assert run(p.analyse_text("x", None)).analysis.summary == SAMPLE.summary


@pytest.mark.parametrize(
    ("code", "msg", "expected_status", "expected_code"),
    [(429, "quota", 429, "AI_RATE_LIMITED"), (403, "API key not valid", 502, "AI_AUTH"), (503, "overloaded", 503, "AI_UNAVAILABLE")],
)
def test_error_mapping(code, msg, expected_status, expected_code):
    p, _ = provider([api_error(code, msg)])
    with pytest.raises(AIError) as e:
        run(p.analyse_text("x", None))
    assert e.value.status == expected_status and e.value.code == expected_code


def test_chat_stream_sends_history_with_roles():
    from app.services.ai.base import ChatTurn

    p, fm = provider([])

    async def collect():
        return [c async for c in p.chat_stream("sys", [ChatTurn("user", "q1"), ChatTurn("assistant", "a1")], "q2")]

    assert "".join(run(collect())) == "Hello there"
    contents = fm.calls[0].contents
    assert [c.role for c in contents] == ["user", "model", "user"]
    assert fm.calls[0].config.system_instruction == "sys"
