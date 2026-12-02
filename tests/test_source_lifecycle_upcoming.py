from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

from conftest import demo_config
from sqlalchemy import text

from echoscope.application.administration import Administration, SourceForm
from echoscope.application.config import Job, RuleSpec, Source
from echoscope.application.ports import RateLimited
from echoscope.application.upcoming import UpcomingAgenda, collect_upcoming
from echoscope.domain.models import utcnow
from echoscope.storage.sqlite import Store


async def test_source_creation_is_preserved_and_maintenance_survives_reopen(tmp_path):
    path = tmp_path / "source.sqlite"
    service = Administration(path, practice=True)
    await service.open()
    form = SourceForm(
        "Evento",
        "Chat de un directo de YouTube",
        "01234567890",
        15,
        lifecycle="transient",
        maintenance_days=3,
    )
    try:
        config = await service.save_source(form)
        source = config.sources[-1]
        assert source.created_at and source.creation_basis == "recorded"
        config = await service.save_source(
            replace(form, label="Nuevo título", maintenance_days=10), source.id
        )
        assert config.sources[-1].created_at == source.created_at
    finally:
        await service.close()
    await service.open()
    try:
        saved = next(
            item for item in (await service.store.configuration()).sources if item.id == source.id
        )
        assert saved.created_at == source.created_at
        assert saved.lifecycle == "transient" and saved.maintenance_days == 10
    finally:
        await service.close()


async def test_legacy_source_uses_first_observation_not_fake_creation(tmp_path):
    store = Store(tmp_path / "legacy.sqlite")
    async with store.opened(write=True):
        config = demo_config()
        await store.configure(config)
        at = utcnow() - timedelta(days=20)
        snapshot = replace((await store.snapshots())["comentarios"], last_at=at)
        await store.start(snapshot)
        legacy = config.model_copy(
            update={
                "sources": [
                    source.model_copy(update={"created_at": None, "creation_basis": "unknown"})
                    for source in config.sources
                ]
            }
        )
        async with store.transaction() as conn:
            await conn.execute(
                text("UPDATE configuration SET payload=:payload"),
                {"payload": legacy.model_dump_json()},
            )
        await store.configure(legacy)
        restored = next(source for source in legacy.sources if source.id == snapshot.source.id)
        assert restored.created_at == at.isoformat() and restored.creation_basis == "observed"


async def test_upcoming_filters_unrelated_ended_and_deduplicates_search(monkeypatch):
    monkeypatch.setenv("ECHOSCOPE_YOUTUBE_KEY", "test-key")
    config = demo_config()
    config.rule_sets = {"avisos": [RuleSpec(id="defensa", phrase="Defensa")]}
    direct = Source(id="live-event", type="youtube_live", params={"video_id": "direct00001"})
    config.sources.append(direct)
    config.jobs.append(Job(id="live-event", source=direct.id, rule_set="avisos"))
    scheduled = (utcnow() + timedelta(days=1)).isoformat()
    calls = []

    async def get(session, endpoint, params, headers):
        calls.append((endpoint, params))
        if endpoint == "search":
            assert params["eventType"] == "upcoming"
            return {
                "items": [
                    {"id": {"videoId": identifier}}
                    for identifier in ["related0001", "related0001", "unrelat0001", "ended000001"]
                ]
            }
        return {
            "items": [
                {
                    "id": identifier,
                    "snippet": {"title": title, "channelTitle": "Canal"},
                    "liveStreamingDetails": {"scheduledStartTime": scheduled, **extra},
                }
                for identifier, title, extra in [
                    ("related0001", "Defensa nacional", {}),
                    ("unrelat0001", "Música", {}),
                    ("ended000001", "Defensa finalizado", {"actualEndTime": scheduled}),
                    ("direct00001", "Mi evento", {}),
                ]
            ]
        }

    monkeypatch.setattr("echoscope.application.upcoming._get", get)
    items, note = await collect_upcoming(config)
    assert {item["id"] for item in items} == {"related0001", "direct00001"}
    assert all(item["scheduled_at"] == scheduled for item in items)
    assert len(calls) == 2 and "YouTube" in note


async def test_agenda_cache_survives_error_and_rate_limits_manual_refresh(tmp_path, monkeypatch):
    service = Administration(tmp_path / "agenda.sqlite", practice=True)
    config = await service.open()
    workspace = SimpleNamespace(service=service, config=config, practice=False)
    agenda = UpcomingAgenda(workspace)
    calls = 0

    async def collect(config, previous):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise RateLimited()
        return [
            {"id": "related0001", "title": "Excelente atención", "terms": ["atención"]}
        ], "Consulta completada"

    monkeypatch.setattr("echoscope.application.upcoming.collect_upcoming", collect)
    try:
        await agenda.refresh()
        await agenda.refresh()
        assert calls == 1 and agenda.public()["items"]
        agenda.next_at = None
        await agenda.refresh()
        assert (
            calls == 2
            and agenda.public()["items"]
            and "sin actualizar" in agenda.public()["detail"]
        )
        other = UpcomingAgenda(SimpleNamespace(service=service, config=config, practice=True))
        await other.start()
        assert other.public()["items"] and other.task is None
    finally:
        await service.close()


async def test_agenda_background_keeps_account_scope_without_browser(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from echoscope.application.secrets import account_secrets, secrets_for_request

    seen = asyncio.Event()
    store = SimpleNamespace(
        desktop_setting=AsyncMock(return_value=None), set_desktop_setting=AsyncMock()
    )
    workspace = SimpleNamespace(
        practice=False, config=demo_config(), service=SimpleNamespace(store=store, worker=object())
    )
    agenda = UpcomingAgenda(workspace)

    async def collect(config, previous):
        assert secrets_for_request()["ECHOSCOPE_YOUTUBE_KEY"] == "account-only"
        seen.set()
        return [], "Completo"

    monkeypatch.setattr("echoscope.application.upcoming.collect_upcoming", collect)
    scope = account_secrets.set({"ECHOSCOPE_YOUTUBE_KEY": "account-only"})
    try:
        await agenda.start()
    finally:
        account_secrets.reset(scope)
    try:
        await asyncio.wait_for(seen.wait(), timeout=2)
        assert agenda.cache["checked_at"]
    finally:
        await agenda.close()
    assert agenda.task is None
