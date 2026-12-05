import asyncio
import json

import pytest

from echoscope.application import ai_runs
from echoscope.application import intelligence as ai


class Settings:
    def __init__(self):
        self.values = {}

    async def set_desktop_setting(self, key, value):
        self.values[key] = value


async def checked(store, config):
    pass


@pytest.mark.parametrize("error", [ai.QuotaExceeded("quota"), ValueError("invalid response")])
async def test_failover_only_on_quota_preserves_context_and_history(monkeypatch, error):
    store = Settings()
    bundle = {"case_id": "case-one", "evidence": [{"id": "E1"}]}
    configs = [ai.AIConfig(model="first"), ai.AIConfig(provider="gemini", model="second")]
    calls = []

    async def generate(config, context, **kwargs):
        calls.append((config.model, context))
        if len(calls) == 1:
            raise error
        return {"facts": [], "inferences": [], "limitations": []}, {"input_tokens": 12, "output_tokens": 3, "total_tokens": 15}

    async def save(*args):
        return "saved-draft"

    monkeypatch.setattr(ai, "generate", generate)
    monkeypatch.setattr(ai, "save_draft", save)
    if isinstance(error, ai.QuotaExceeded):
        result = await ai_runs.execute(store, "run", "package", bundle, configs, checked)
        assert result["status"] == "succeeded" and result["draft_id"] == "saved-draft"
        assert [c[0] for c in calls] == ["first", "second"]
        assert all(c[1] is bundle for c in calls)
        assert "switching" in [e["status"] for e in result["events"]]
    else:
        with pytest.raises(ValueError):
            await ai_runs.execute(store, "run", "package", bundle, configs, checked)
        assert len(calls) == 1
    persisted = json.loads(store.values["ai_run:run"])
    assert persisted["bundle"] == bundle and persisted["instructions"] == ai.INSTRUCTIONS


async def test_all_quotas_exhausted_leave_recoverable_context(monkeypatch):
    store = Settings()

    async def generate(*args, **kwargs):
        raise ai.QuotaExceeded("quota")

    monkeypatch.setattr(ai, "generate", generate)
    result = await ai_runs.execute(
        store, "run", "package", {"case_id": "one"}, [ai.AIConfig(model="first")], checked
    )
    assert result["status"] == "exhausted" and result["draft_id"] is None
    assert json.loads(store.values["ai_run:run"])["bundle"] == {"case_id": "one"}


async def test_cancellation_records_interruption_and_preserves_context(monkeypatch):
    store = Settings()
    started = asyncio.Event()

    async def generate(*args, **kwargs):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(ai, "generate", generate)
    task = asyncio.create_task(ai_runs.execute(
        store, "run", "package", {"case_id": "one"}, [ai.AIConfig(model="first")], checked
    ))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert json.loads(store.values["ai_run:run"])["status"] == "interrupted"

