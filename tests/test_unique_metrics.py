from dataclasses import replace

from conftest import demo_config
from sqlalchemy import text

from echoscope.domain.identity import alert_key, record_identity
from echoscope.domain.models import HistoryQuery, Kind, Message, Observation, utcnow
from echoscope.domain.rules import evaluate
from echoscope.storage.sqlite import Store


async def test_edits_unique_across_jobs_discard_and_metrics(tmp_path):
    store = Store(tmp_path / "unique.sqlite")
    config = demo_config()
    async with store.opened(write=True):
        await store.configure(config)
        snapshot = (await store.snapshots())["comentarios"]
        snapshot = replace(snapshot, last_at=utcnow())
        execution = await store.start(snapshot)
        rules = tuple(rule.compile() for rule in config.rule_sets["avisos"])
        message = Message(
            Kind.NEWS_ARTICLE,
            "rss:a",
            "article",
            "feed",
            "Excelente atención",
            title="Una nota",
            url="https://medio.uy/nota?utm_source=rss",
        )

        def observe(item):
            return (Observation(item, evaluate(item.text, rules)),)

        await store.apply(snapshot, execution, observe(message), True)
        updated = replace(message, text="Excelente atención al cliente")
        await store.apply(snapshot, execution, observe(updated), True)
        await store.apply(
            replace(snapshot, job=snapshot.job.model_copy(update={"id": "other"})),
            execution,
            observe(updated),
            True,
        )
        rows = await store.messages(HistoryQuery())
        assert len(rows) == 1 and rows[0].observation.message.text == updated.text
        stats = await store.metrics()
        assert sum(row["value"] for row in stats["sources"]) == 1
        assert stats["words"]
        await store.set_alert_reviews([alert_key(rows[0])], "dismissed")
        assert not await store.messages(HistoryQuery())
        assert record_identity(message) in await store.discarded_identities()
        await store.apply(
            snapshot,
            execution,
            observe(replace(updated, text="Excelente atención otra edición")),
            True,
        )
        assert not await store.messages(HistoryQuery())
        async with store.reader() as conn:
            for table in ("messages", "message_versions", "alerts", "match_occurrences"):
                assert await conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0
        assert not (await store.metrics())["sources"]


def test_news_alias_and_distinct_comments():
    article = Message(
        Kind.NEWS_ARTICLE,
        "rss:a",
        "guid",
        "feed",
        "texto",
        url="http://www.medio.uy/nota/?utm_source=rss",
    )
    assert record_identity(article) == record_identity(
        replace(article, origin="html:b", external_id="other", url="https://medio.uy/nota")
    )
    comment = Message(Kind.PRESS_COMMENT, "comments:a", "1", "resource", "igual")
    assert record_identity(comment) != record_identity(replace(comment, external_id="2"))


async def test_metrics_zero_days_and_full_total_with_limited_ranking(tmp_path):
    from datetime import timedelta

    store = Store(tmp_path / "daily.sqlite")
    async with store.opened(write=True):
        await store.configure(demo_config())
        snapshot = replace((await store.snapshots())["comentarios"], last_at=utcnow())
        execution = await store.start(snapshot)
        now = utcnow()
        observations = tuple(
            Observation(
                Message(
                    Kind.PRESS_COMMENT,
                    "fixture",
                    str(index),
                    "r",
                    "dato",
                    captured_at=now - timedelta(days=day),
                ),
                (),
            )
            for index, day in enumerate([0, 0, 2])
        )
        await store.apply(snapshot, execution, observations, True)
        data = await store.metrics(days=3, limit=3)
        assert [row["value"] for row in data["timeline"]] == [1, 0, 2]
        assert data["summary"]["total"] == 3
        assert data["summary"]["sources"] == 1
        assert (await store.metrics(days=3, limit=1))["timeline"] == [
            {"label": now.date().isoformat(), "value": 2}
        ]
        assert (await store.metrics(days=3, source="inexistente"))["summary"]["total"] == 0
