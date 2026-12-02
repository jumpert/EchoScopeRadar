from dataclasses import replace
from datetime import UTC, datetime, time, timedelta

from aiohttp.test_utils import TestClient, TestServer

from echoscope.application.config import RuleSpec
from echoscope.domain.models import Kind, Message, Observation, utcnow
from echoscope.domain.rules import evaluate
from echoscope.presentation.web import KEY, create_app


async def test_board_filters_displayed_event_dates_across_panels_and_alerts(tmp_path):
    app = create_app(tmp_path / "dates.sqlite", practice=True, auto_start=False)
    async with TestClient(TestServer(app)) as client:
        state = app[KEY]
        state.authority = client.make_url("/").authority
        config = state.config
        config.rule_sets["avisos"] = [RuleSpec(id="defensa", phrase="Defensa")]
        await state.service.store.configure(config)
        snapshot = replace((await state.service.store.snapshots())["comentarios"], last_at=utcnow())
        execution = await state.service.store.start(snapshot)
        # A complete day in Uruguay: 03:00 UTC through the next 03:00 UTC, exclusive.
        since = datetime.combine(utcnow().date() - timedelta(days=1), time(3), UTC)
        until = since + timedelta(days=1)
        kinds = [
            Kind.NEWS_ARTICLE,
            Kind.YOUTUBE_VIDEO,
            Kind.LIVE_CHAT,
            Kind.PRESS_COMMENT,
            Kind.REVIEW,
            Kind.FORUM_POST,
            Kind.SOCIAL_COMMENT,
        ]
        messages = [
            Message(
                kind,
                "fixture",
                kind.value,
                "resource",
                "Defensa",
                published_at=since + timedelta(hours=2),
            )
            for kind in kinds
        ]
        messages += [
            Message(
                Kind.NEWS_ARTICLE,
                "fixture",
                "last-microsecond",
                "r",
                "Defensa",
                published_at=until - timedelta(microseconds=1),
            ),
            Message(
                Kind.PRESS_COMMENT,
                "fixture",
                "fallback",
                "r",
                "Defensa",
                captured_at=since + timedelta(hours=1),
            ),
            Message(
                Kind.NEWS_ARTICLE, "fixture", "at-exclusive-end", "r", "Defensa", published_at=until
            ),
            Message(
                Kind.PRESS_COMMENT,
                "fixture",
                "before-start",
                "r",
                "Defensa",
                published_at=since - timedelta(microseconds=1),
            ),
        ]
        rules = tuple(rule.compile() for rule in config.rule_sets["avisos"])
        await state.service.store.apply(
            snapshot,
            execution,
            tuple(Observation(message, evaluate(message.text, rules)) for message in messages),
            True,
        )
        params = {
            "panels": "news,youtube,live,press,reviews,forum,social",
            "limit": 200,
            "alert_limit": 500,
            "event_since": since.isoformat(),
            "event_until": until.isoformat(),
        }
        response = await client.get("/api/board", params=params)
        assert response.status == 200
        data = await response.json()
        rows = [row for panel in data["panels"].values() for row in panel]
        assert len(rows) == 9 and len(data["alerts"]) == 9
        assert all(data["panels"][key] for key in data["panels"])
        assert all(
            row["date"] >= since.isoformat() and row["date"] < until.isoformat() for row in rows
        )
        assert all("published" in row and "captured" in row for row in rows)
        fallback = next(row for row in rows if row["published"] is None)
        assert fallback["date"] == fallback["captured"]
        # The same query by capture date is intentionally different from publication date.
        assert (
            await client.get(
                "/api/board",
                params=params
                | {"event_until": since.isoformat(), "event_since": until.isoformat()},
            )
        ).status == 400
        assert (await client.get("/api/board", params={"event_since": "not-a-date"})).status == 400
        assert (
            await client.get("/api/board", params={"event_since": "2026-11-20T00:00:00"})
        ).status == 400
