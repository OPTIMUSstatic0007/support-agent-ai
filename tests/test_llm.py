import json
from types import SimpleNamespace

import httpx
import pytest

from app.llm.base import ModelUnavailable
from app.llm.gemini import GeminiLLM
from app.llm.ollama import OllamaLLM

SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}


def ollama(handler):
    return OllamaLLM("http://test", "chat", "embed", transport=httpx.MockTransport(handler))


def reply(content):
    return httpx.Response(200, json={"message": {"content": content}})


def test_ollama_request_has_the_agreed_settings():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return reply('{"a": "ok"}')

    assert ollama(handler).chat_json("sys", [{"role": "user", "content": "q"}], SCHEMA) == {"a": "ok"}
    assert seen[0]["options"]["num_ctx"] == 8192
    assert seen[0]["think"] is False
    assert seen[0]["format"] == SCHEMA


def test_ollama_retries_bad_json_once():
    answers = iter(["not json", '{"a": "ok"}'])
    assert ollama(lambda r: reply(next(answers))).chat_json("s", [], SCHEMA) == {"a": "ok"}


@pytest.mark.parametrize("content", ["not json", "[]", '{"b": 1}'])
def test_ollama_gives_up_after_two_bad_replies(content):
    calls = []

    def handler(request):
        calls.append(1)
        return reply(content)

    with pytest.raises(ModelUnavailable):
        ollama(handler).chat_json("s", [], SCHEMA)
    assert len(calls) == 2


def test_ollama_not_running():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(ModelUnavailable):
        ollama(handler).chat_json("s", [], SCHEMA)
    with pytest.raises(ModelUnavailable):
        ollama(handler).embed(["x"])


def test_gemini_maps_roles_and_wraps_errors():
    seen = {}

    def generate_content(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(text='{"a": "ok"}')

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    llm = GeminiLLM("", "m", "e", client=client)
    assert llm.chat_json("sys", [{"role": "assistant", "content": "hi"}], SCHEMA) == {"a": "ok"}
    assert seen["contents"][0].role == "model"

    def broken(**kwargs):
        raise RuntimeError("quota")

    client.models.generate_content = broken
    with pytest.raises(ModelUnavailable):
        llm.chat_json("sys", [], SCHEMA)


def test_gemini_needs_a_key():
    with pytest.raises(ModelUnavailable):
        GeminiLLM("", "", "e")
