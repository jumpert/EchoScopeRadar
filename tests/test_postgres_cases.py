import asyncio
import json
import os
import re
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from conftest import demo_config
from sqlalchemy import func, select, text

from echoscope.application.intelligence import build_bundle, review_draft, save_draft
from echoscope.domain.identity import alert_key
from echoscope.domain.models import HistoryQuery, Kind, Message, Observation, utcnow
from echoscope.storage import relational_schema as db
from echoscope.storage.postgres import Store


async def test_current_sql_guide_runs_on_postgresql(pg_store):
    document = Path("docs/consulta-base-datos.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```sql\n(.*?)```", document, flags=re.S)
    assert blocks
    async with pg_store.reader() as conn:
        for block in blocks:
            for statement in block.split(";"):
                if statement.strip():
                    await conn.execute(text(statement.replace("radar_local.", pg_store.schema + ".")))


async def test_ai_submission_http_failover_polling_recovery_and_approval(pg_store, monkeypatch, tmp_path):
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    from cryptography.fernet import Fernet

    from echoscope.application import intelligence as ai
    from echoscope.presentation.web import KEY, Workspace, create_app

    monkeypatch.setenv("ECHOSCOPE_DATA_DIR", str(tmp_path))
    await pg_store.configure(demo_config())
    case = (await pg_store.cases())[0]
    await capture(pg_store)
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def provider(request):
        body = await request.json()
        calls.append(body)
        if "iniciar" in body["model"]:
            started.set()
            await release.wait()
            return web.Response(status=429)
        return web.json_response({"message": {"content": json.dumps({
            "facts": [], "inferences": [], "limitations": ["Prueba de aceptación controlada"],
        })}})

    provider_app = web.Application()
    provider_app.router.add_post("/api/chat", provider)
    async with TestServer(provider_app) as model:
        state = Workspace(pg_store.url, False, False, store=pg_store, cipher=Fernet(Fernet.generate_key()))
        state.config = await pg_store.configuration()
        app = create_app(pg_store.url, auto_start=False)
        app.cleanup_ctx.clear()
        app[KEY] = state
        async with TestClient(TestServer(app)) as client:
            state.authority = client.make_url("/").host + ":" + str(client.make_url("/").port)
            headers = {"Origin": str(client.make_url("/")).rstrip("/"), "X-EchoScope-Token": state.token}

            async def post(operation, payload):
                return await client.post("/api/analysis/" + operation, json=payload, headers=headers)

            configs = [ai.AIConfig(provider="ollama", model=name, endpoint=str(model.make_url("/")))
                       for name in ("iniciar", "alternativa")]
            for config in configs:
                await pg_store.set_desktop_setting("ai_test:" + ai.connection_identity(config), utcnow().isoformat())
                response = await post("config", config.model_dump())
                assert response.status == 200, await response.text()
            # Primary is explicitly restored after registering its alternative.
            assert (await post("config", configs[0].model_dump())).status == 200
            connections = await (await post("connections", {})).json()
            assert len(connections["connections"]) == 2
            today = utcnow().date().isoformat()
            packet = await (await post("bundle", {"case_id": case["id"], "start": today,
                                                 "end": today, "timezone": "UTC"})).json()
            run_id = uuid4().hex
            fields = {"id": packet["id"], "run_id": run_id, "confirm_send": True,
                      "alternatives": [ai.connection_identity(configs[1])]}
            assert (await post("generate", fields | {"confirm_send": False})).status == 400
            assert (await post("run-status", {"run_id": 123})).status == 400
            assert (await post("generate", fields | {"run_id": 123})).status == 400
            assert (await post("generate", fields | {"alternatives": ["unknown"]})).status == 400
            work = asyncio.create_task(post("generate", fields))
            await asyncio.wait_for(started.wait(), 10)
            status = await (await post("run-status", {"run_id": run_id})).json()
            assert status["status"] == "sending"
            assert status["bundle"] == packet["bundle"]
            duplicate = asyncio.create_task(post("generate", fields))
            release.set()
            response = await asyncio.wait_for(work, 15)
            assert response.status == 200, await response.text()
            assert (await duplicate).status == 400
            result = await response.json()
            assert result["run"]["status"] == "succeeded"
            assert [e["status"] for e in result["run"]["events"]] == [
                "preparing", "sending", "quota_exceeded", "switching", "sending", "saving", "succeeded",
            ]
            assert len(calls) == 2 and calls[0]["messages"] == calls[1]["messages"]
            # Fresh HTTP request recovers the persisted result; replay is refused.
            recovered = await (await post("run-status", {"run_id": run_id})).json()
            assert recovered["draft_id"] == result["id"]
            assert (await post("generate", fields)).status == 400
            assert len(calls) == 2
            rows = await (await post("list", {"case_id": case["id"]})).json()
            draft = next(d for d in rows["drafts"] if d["id"] == result["id"])
            assert draft["model"] == "alternativa" and draft["status"] == "draft"
            assert (await post("review", {"id": draft["id"], "response": draft["response"],
                                           "approve": True})).status == 200
            for scope in (case["id"], None):
                pdf = await client.post("/api/report", json={"case_id": scope, "start": today,
                    "end": today, "timezone": "UTC", "draft_ids": [draft["id"]]}, headers=headers)
                assert pdf.status == 200, await pdf.text()
                assert (await pdf.read()).startswith(b"%PDF")
            await state.service._stop()


@pytest_asyncio.fixture
async def pg_store():
    target = os.environ.get("ECHOSCOPE_TEST_PG_URL")
    if not target:
        pytest.skip("ECHOSCOPE_TEST_PG_URL is required for real PostgreSQL integration tests")
    schema = "radar_pytest_" + uuid4().hex[:16]
    store = Store(target, schema=schema)
    await store.migrate(create_schema=True)
    try:
        async with store.opened(write=True):
            yield store
    finally:
        async with store.engine.begin() as conn:
            await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await store.engine.dispose()


async def capture(store, body="Excelente atención", external="one", when=None):
    snapshot = (await store.snapshots())["comentarios"]
    snapshot = replace(snapshot, last_at=utcnow())
    execution = await store.start(snapshot)
    message = Message(
        Kind.PRESS_COMMENT,
        "comments:test",
        external,
        "article",
        body,
        captured_at=when or utcnow(),
        url="https://example.org/article",
    )
    await store.apply(snapshot, execution, (Observation(message),), True)
    await store.finish(snapshot, execution, "OK")
    return message


async def test_three_cases_shared_capture_history_and_scoped_discard(pg_store):
    store = pg_store
    config = demo_config()
    await store.configure(config)
    first = (await store.cases())[0]
    source = next(j.source for j in config.jobs if j.id == "comentarios")
    await store.save_case(case_id=first["id"], subject="Uno", sources=[source])
    second = await store.save_case(subject="Dos", sources=[source], rules=first["rules"])
    third = await store.save_case(subject="Tres", sources=[source], rules=first["rules"])
    with pytest.raises(ValueError, match="tres"):
        await store.save_case(subject="Cuatro")
    await capture(store)
    assert len(await store.messages(HistoryQuery(case_id=second))) == 1
    async with store.reader() as conn:
        assert await conn.scalar(select(func.count()).select_from(db.message_versions)) == 1
        assert await conn.scalar(select(func.count()).select_from(db.evaluations)) == 3
    first_rows = await store.messages(HistoryQuery(case_id=first["id"]))
    await store.set_alert_reviews([alert_key(first_rows[0])], "dismissed")
    assert not await store.messages(HistoryQuery(case_id=first["id"]))
    assert len(await store.messages(HistoryQuery(case_id=second))) == 1
    assert len(await store.messages(HistoryQuery(case_id=first["id"], include_history=True))) == 1
    await store.save_case(
        case_id=second, subject="Dos editado", rules=[{"id": "nuevo", "phrase": "otra frase"}]
    )
    await capture(store, body="Excelente atención editada")
    history = await store.messages(HistoryQuery(case_id=second, include_history=True))
    assert len(history) == 2 and any(r.observation.matches for r in history)
    assert len((await store.case_history(second))["revisions"]) == 2
    # Retention and discard never erase evidence.
    await store.purge()
    async with store.reader() as conn:
        assert await conn.scalar(select(func.count()).select_from(db.message_versions)) == 2
    await store.save_case(case_id=third, subject="Tres", state="archived")
    assert await store.save_case(subject="Cuatro")


async def test_revert_revision_retrospective_and_draft_review(pg_store):
    store = pg_store
    await store.configure(demo_config())
    case = (await store.cases())[0]
    await capture(store)
    await store.save_case(
        case_id=case["id"], subject="Caso", rules=[{"id": "n", "phrase": "Excelente"}]
    )
    await store.save_case(case_id=case["id"], subject="Caso", rules=case["rules"])
    revisions = (await store.case_history(case["id"]))["revisions"]
    assert len(revisions) == 3 and revisions[0]["id"] != revisions[-1]["id"]
    count = await store.reevaluate(
        case["id"],
        revisions[1]["id"],
        (utcnow() - timedelta(days=1)).isoformat(),
        (utcnow() + timedelta(days=1)).isoformat(),
    )
    assert count == 1
    assert {
        r.evaluation_mode
        for r in await store.messages(HistoryQuery(case_id=case["id"], include_history=True))
    } == {"capture", "retrospective"}
    today = utcnow().date().isoformat()
    async with store.consistent_read():
        bundle = await build_bundle(store, case["id"], today, today, "UTC")
    response = {
        "facts": [
            {"text": "Se observó una coincidencia.", "references": [bundle["evidence"][0]["id"]]}
        ],
        "inferences": [],
        "limitations": [],
    }
    identifier = await save_draft(store, bundle, response)
    with pytest.raises(ValueError):
        await review_draft(
            store, identifier, {"facts": [{"text": "Inválido", "references": ["E999999"]}]}, True
        )
    await review_draft(store, identifier, response, True)
    with pytest.raises(ValueError):
        await review_draft(store, identifier, response, True)


async def test_lease_isolation_and_concurrent_slots(pg_store):
    store = pg_store
    await store.configure(demo_config())
    other = Store(store.url, schema=store.schema)
    with pytest.raises(ValueError, match="motor"):
        async with other.opened(write=True):
            pass
    import asyncio

    results = await asyncio.gather(
        *(store.save_case(subject=f"Case {n}") for n in range(4)), return_exceptions=True
    )
    assert sum(isinstance(r, str) for r in results) == 2
    assert sum(isinstance(r, ValueError) for r in results) == 2


async def test_lost_connection_reacquires_exclusive_lease(pg_store):
    from echoscope.application.ports import StorageUnavailable

    await pg_store.configure(demo_config())
    await pg_store._lease.invalidate()
    other = Store(pg_store.url, schema=pg_store.schema)
    async with other.opened(write=True):
        with pytest.raises(StorageUnavailable):
            await pg_store.set_desktop_setting("recovery", "must-wait")
    await pg_store.set_desktop_setting("recovery", "recovered")
    assert await pg_store.desktop_setting("recovery") == "recovered"


async def test_shared_fetch_and_pause_keep_other_cases_running(pg_store):
    import asyncio

    from echoscope.application.config import Configuration, Job, RuleSpec, Source, StrictModel
    from echoscope.application.engine import Radar
    from echoscope.application.ports import ConnectorType
    from echoscope.domain.models import Batch

    calls = []

    class Poll:
        async def poll(self, request):
            calls.append(request.source.id)
            yield Batch(
                (Message(Kind.PRESS_COMMENT, "shared", "1", "resource", "palabra"),), "done"
            )

    config = Configuration(
        version=1,
        sources=[Source(id="one", type="shared"), Source(id="alias", type="shared")],
        jobs=[
            Job(id="one", source="one", rule_set="first", interval_s=60.0),
            Job(id="alias", source="alias", rule_set="first", interval_s=86400.0),
        ],
        rule_sets={"first": [RuleSpec(id="word", phrase="palabra")]},
    )
    await pg_store.configure(config)
    first = (await pg_store.cases())[0]
    second = await pg_store.save_case(subject="Second", sources=["alias"], rules=first["rules"])
    third = await pg_store.save_case(subject="Third", sources=["one"], rules=first["rules"])
    connector = ConnectorType("shared", "poll", StrictModel, Poll)
    radar = Radar(pg_store, {"shared": connector})
    worker = asyncio.create_task(radar.run())
    try:
        await asyncio.wait_for(radar.ready.wait(), 5)
        async with asyncio.timeout(5):
            while not calls or radar.tasks:
                await asyncio.sleep(0.01)
        assert calls == ["one"]
        for identifier in ["first", second, third]:
            assert len(await pg_store.messages(HistoryQuery(case_id=identifier))) == 1
        await pg_store.save_case(case_id=second, subject="Second", state="paused")
        await radar.reload_cases()
        assert not worker.done() and radar.active_sources == {"one", "alias"}
    finally:
        radar.stop()
        await worker


async def test_readonly_import_preserves_rules_and_is_idempotent(pg_store, tmp_path):
    from hashlib import sha256

    from echoscope.storage.import_sqlite import import_sqlite
    from echoscope.storage.sqlite import Store as SQLiteStore

    path = tmp_path / "legacy.sqlite"
    source = SQLiteStore(path)
    async with source.opened(write=True):
        await source.configure(demo_config())
        from echoscope.application.engine import Radar
        from echoscope.bootstrap import registry

        await Radar(source, registry()).run_once("comentarios")
    digest = sha256(path.read_bytes()).hexdigest()
    manifest = await import_sqlite(pg_store, path)
    assert manifest["version_hashes_verified"] > 0
    assert manifest["source_counts"]["alerts"] == manifest["target_counts"]["alerts"]
    assert (await import_sqlite(pg_store, path))["already_imported"]
    assert sha256(path.read_bytes()).hexdigest() == digest
    rows = await pg_store.messages(HistoryQuery(include_history=True))
    assert rows and all(r.evaluation_mode == "imported_unknown" for r in rows)


@pytest.mark.parametrize("revision", ["001", "002", "003", "004", "005"])
async def test_import_every_legacy_revision_without_upgrading_source(pg_store, tmp_path, revision):
    import sqlite3
    from hashlib import sha256
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    from echoscope.storage.import_sqlite import import_sqlite

    path = tmp_path / f"legacy-{revision}.sqlite"
    cfg = Config()
    cfg.set_main_option(
        "script_location", str(Path(__file__).parents[1] / "src/echoscope/storage/migrations")
    )
    cfg.set_main_option("sqlalchemy.url", "sqlite:///" + path.as_posix())
    command.upgrade(cfg, revision)
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO configuration VALUES(1,?)", (demo_config().model_dump_json(),))
        conn.execute(
            "INSERT INTO messages(id,origin,external_id) VALUES(1,'rss:test','same-external')"
        )
        for index, body in [(1, "Texto original"), (2, "Texto editado")]:
            conn.execute(
                "INSERT INTO message_versions(id,message,digest,body) VALUES(?,1,?,?)",
                (index, sha256(body.encode()).hexdigest(), body),
            )
        for index, job, version in [
            (1, "comentarios", 1),
            (2, "old-job", 1),
            (3, "comentarios", 2),
        ]:
            metadata = {
                "kind": "NEWS_ARTICLE",
                "origin": "rss:test",
                "external_id": "same-external",
                "resource_id": "feed",
                "captured_at": f"2026-11-2{index}T12:00:00+00:00",
                "url": f"https://example.org/article-{version}",
                "author": f"Autor {index}",
            }
            conn.execute(
                "INSERT INTO message_sources(id,job,source,version,metadata,captured,expires) VALUES(?,?,'comentarios',?,?,?,'2027-01-01T00:00:00+00:00')",
                (index, job, version, json.dumps(metadata), metadata["captured_at"]),
            )
    digest = sha256(path.read_bytes()).hexdigest()
    result = await import_sqlite(pg_store, path)
    assert result["source_counts"]["messages"] == result["target_counts"]["messages"] == 1
    assert result["target_counts"]["message_sources"] == 3
    assert result["target_counts"]["message_versions"] == 2
    assert sha256(path.read_bytes()).hexdigest() == digest
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone()[0] == revision


async def test_case_http_scope_reports_and_manual_analysis(pg_store, monkeypatch, tmp_path):
    monkeypatch.setenv("ECHOSCOPE_DATA_DIR", str(tmp_path))
    from aiohttp.test_utils import TestClient, TestServer
    from cryptography.fernet import Fernet

    from echoscope.presentation.web import KEY, Workspace, create_app

    await pg_store.configure(demo_config())
    first = (await pg_store.cases())[0]
    source = next(j.source for j in demo_config().jobs if j.id == "comentarios")
    second = await pg_store.save_case(
        subject="Segundo asunto", sources=[source], rules=first["rules"]
    )
    await capture(pg_store)
    # Existing leased store is injected; the HTTP app owns no second engine lease.
    state = Workspace.__new__(Workspace)
    Workspace.__init__(
        state, pg_store.url, False, False, store=pg_store, cipher=Fernet(Fernet.generate_key())
    )
    state.config = await pg_store.configuration()
    app = create_app(pg_store.url, auto_start=False)
    app.cleanup_ctx.clear()
    app[KEY] = state
    async with TestClient(TestServer(app)) as client:
        state.authority = client.make_url("/").host + ":" + str(client.make_url("/").port)
        origin = str(client.make_url("/")).rstrip("/")
        headers = {
            "Origin": origin,
            "X-EchoScope-Token": state.token,
            "X-EchoScope-Case": first["id"],
        }
        board = await client.get("/api/board", headers={"X-EchoScope-Case": second})
        data = await board.json()
        assert board.status == 200 and all(a["case_id"] == second for a in data["alerts"])
        assert (
            await client.get("/api/metrics", headers={"X-EchoScope-Case": "other-workspace"})
        ).status == 400
        today = utcnow().date().isoformat()
        packet = await client.post(
            "/api/analysis/bundle",
            json={"case_id": first["id"], "start": today, "end": today, "timezone": "UTC"},
            headers=headers,
        )
        assert packet.status == 200, await packet.text()
        packet = await packet.json()
        response = {
            "facts": [
                {
                    "text": "Evidencia revisada",
                    "references": [packet["bundle"]["evidence"][0]["id"]],
                }
            ],
            "inferences": [],
            "limitations": [],
        }
        draft = await client.post(
            "/api/analysis/manual", json={"id": packet["id"], "response": response}, headers=headers
        )
        assert draft.status == 200, await draft.text()
        draft = await draft.json()
        report_fields = {
            "case_id": first["id"],
            "start": today,
            "end": today,
            "timezone": "UTC",
            "draft_ids": [draft["id"]],
        }
        assert (await client.post("/api/report", json=report_fields, headers=headers)).status == 400
        approved = await client.post(
            "/api/analysis/review",
            json={"id": draft["id"], "response": response, "approve": True},
            headers=headers,
        )
        assert approved.status == 200, await approved.text()
        report = await client.post("/api/report", json=report_fields, headers=headers)
        assert report.status == 200, await report.text()
        assert (await report.read()).startswith(b"%PDF")
        await state.service._stop()


async def test_report_excludes_midnight_of_next_day(pg_store):
    from datetime import UTC, datetime

    await pg_store.configure(demo_config())
    case = (await pg_store.cases())[0]
    await capture(pg_store, when=datetime(2026, 11, 21, tzinfo=UTC))
    bundle = await build_bundle(pg_store, case["id"], "2026-11-20", "2026-11-20", "UTC")
    assert bundle["metrics"]["summary"]["total"] == 0
    assert bundle["metrics"]["timeline"] == [{"label": "2026-11-20", "value": 0}]


async def test_report_does_not_compare_incomplete_historical_coverage(pg_store):
    from datetime import UTC, datetime

    await pg_store.configure(demo_config())
    case = (await pg_store.cases())[0]
    await capture(pg_store, external="previous", when=datetime(2026, 11, 19, 12, tzinfo=UTC))
    await capture(pg_store, external="current", when=datetime(2026, 11, 20, 12, tzinfo=UTC))
    bundle = await build_bundle(pg_store, case["id"], "2026-11-20", "2026-11-20", "UTC")
    assert bundle["previous_total"] == 1
    assert bundle["variation_pct"] is None and not bundle["comparison_available"]
    assert any("cobertura" in finding["text"] for finding in bundle["local_findings"])
