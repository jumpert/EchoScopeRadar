import json

import pytest

from echoscope.application import intelligence as ai


def test_synthesis_rejects_cross_case_references_and_invalid_dates():
    bundle = {"evidence": [{"id": "E1"}]}
    with pytest.raises(ValueError):
        ai.validate_synthesis({"facts": [{"text": "Dato ajeno", "references": ["E2"]}]}, bundle)
    with pytest.raises(ValueError):
        ai.bounds("2026-12-02", "2026-12-01", "UTC")
    with pytest.raises(ValueError):
        ai.bounds("2026-12-01", "2026-12-01", "Invalid/Zone")
    start, end = ai.bounds("2026-12-01", "2026-12-01", "America/Montevideo")
    assert start.hour == 3 and (end - start).total_seconds() == 86400


@pytest.mark.parametrize(
    "provider,path",
    [
        ("openai", "/responses"),
        ("anthropic", "/messages"),
        ("gemini", "/models/test-model:generateContent"),
        ("compatible", "/chat/completions"),
        ("ollama", "/api/chat"),
    ],
)
async def test_provider_adapters_validate_model_response(monkeypatch, provider, path):
    synthesis = json.dumps(
        {"facts": [{"text": "Hallazgo", "references": ["E1"]}], "inferences": [], "limitations": []}
    )
    responses = {
        "openai": {"output": [{"content": [{"type": "output_text", "text": synthesis}]}]},
        "anthropic": {"content": [{"type": "text", "text": synthesis}]},
        "gemini": {"candidates": [{"content": {"parts": [{"text": synthesis}]}}]},
        "compatible": {"choices": [{"message": {"content": synthesis}}]},
        "ollama": {"message": {"content": synthesis}},
    }
    observed = {}

    class Content:
        async def iter_chunked(self, size):
            yield json.dumps(responses[provider]).encode()

    class Response:
        status = 200
        content = Content()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

    class Session:
        def __init__(self, **kwargs):
            self.connector = kwargs["connector"]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            await self.connector.close()

        def post(self, url, **kwargs):
            observed.update(url=url, **kwargs)
            return Response()

    monkeypatch.setattr(ai.aiohttp, "ClientSession", Session)
    monkeypatch.setenv(
        {
            "openai": "ECHOSCOPE_OPENAI_KEY",
            "anthropic": "ECHOSCOPE_ANTHROPIC_KEY",
            "gemini": "ECHOSCOPE_GEMINI_KEY",
            "compatible": "ECHOSCOPE_COMPATIBLE_KEY",
            "ollama": "ECHOSCOPE_OLLAMA_KEY",
        }[provider],
        "test-secret",
    )
    endpoint = "http://127.0.0.1:11434" if provider in {"compatible", "ollama"} else ""
    answer = await ai.generate(
        ai.AIConfig(provider=provider, model="test-model", endpoint=endpoint),
        {"evidence": [{"id": "E1"}]},
    )
    assert answer["facts"][0]["references"] == ["E1"]
    assert (
        observed["url"].endswith(path) and observed["json"]["model"] == "test-model"
        if provider != "gemini"
        else observed["url"].endswith(path)
    )
    assert observed["allow_redirects"] is False


async def test_no_data_sent_to_unvalidated_endpoint():
    with pytest.raises(ValueError):
        await ai.generate(
            ai.AIConfig(
                provider="compatible", model="test", endpoint="https://user:secret@example.org"
            ),
            {"evidence": []},
        )


@pytest.mark.parametrize("status", [200, 402, 429, 401, 403, 500])
async def test_actual_http_adapter_classifies_quota_without_leaking_body(status):
    from aiohttp import web
    from aiohttp.test_utils import TestServer

    async def respond(request):
        body = await request.json()
        assert body["model"] == "local-test"
        if status != 200:
            return web.Response(status=status, text="secret-provider-debug")
        return web.json_response({"message": {"content": json.dumps({
            "facts": [], "inferences": [], "limitations": ["Prueba local"],
        })}})

    app = web.Application()
    app.router.add_post("/api/chat", respond)
    async with TestServer(app) as server:
        config = ai.AIConfig(provider="ollama", model="local-test", endpoint=str(server.make_url("/")))
        if status == 200:
            assert (await ai.generate(config, {"evidence": []}))["limitations"] == ["Prueba local"]
        else:
            with pytest.raises(ValueError) as error:
                await ai.generate(config, {"evidence": []})
            assert isinstance(error.value, ai.QuotaExceeded) == (status in {402, 429})
            assert "secret-provider-debug" not in str(error.value)
