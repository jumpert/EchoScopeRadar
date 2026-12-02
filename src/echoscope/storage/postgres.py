"""PostgreSQL persistence; one isolated schema and engine lease per workspace."""

import asyncio
import json
import re
from collections import Counter
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from dataclasses import asdict
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from echoscope.application.config import Configuration, RuleSpec
from echoscope.application.ports import StorageUnavailable
from echoscope.domain.identity import record_identity
from echoscope.domain.models import (
    HistoryQuery,
    Kind,
    Match,
    Message,
    Observation,
    Result,
    Severity,
    category,
    utcnow,
)
from echoscope.domain.rules import evaluate
from echoscope.domain.tone import message_tone
from echoscope.settings import runtime_settings

from . import relational_schema as db
from .sqlite import Store as RuntimeStore
from .sqlite import _date, _iso


def workspace_schema(username):
    return "radar_" + sha256(username.encode()).hexdigest()[:32]


class Store(RuntimeStore):
    external = True

    def __init__(self, target, *, schema="radar_local", actor="local"):
        url = make_url(str(target)) if isinstance(target, str) else target
        if not re.fullmatch(r"radar_[a-z0-9_]{1,48}", schema):
            raise ValueError("Espacio de base de datos no válido.")
        self.schema, self.actor = schema, actor
        self.url = url.set(drivername="postgresql+asyncpg")
        settings = runtime_settings()
        self.engine = create_async_engine(
            self.url,
            pool_pre_ping=True,
            pool_size=settings.database_pool_size,
            max_overflow=0,
            pool_timeout=settings.database_pool_timeout_s,
            hide_parameters=True,
            connect_args={"server_settings": {"search_path": f"{schema},public"}, "timeout": 5},
        )
        self._writer = asyncio.Lock()
        self._lease = None
        self._write_enabled = False
        self.match_methods = True
        self._snapshot_connection = ContextVar("postgres_read_" + schema, default=None)

    @asynccontextmanager
    async def reader(self):
        current = self._snapshot_connection.get()
        if current is not None:
            yield current
            return
        async with super().reader() as conn:
            yield conn

    @asynccontextmanager
    async def consistent_read(self):
        async with self.engine.connect() as conn:
            conn = await conn.execution_options(isolation_level="REPEATABLE READ")
            async with conn.begin():
                await conn.execute(text("SET TRANSACTION READ ONLY"))
                token = self._snapshot_connection.set(conn)
                try:
                    yield
                finally:
                    self._snapshot_connection.reset(token)

    async def executions(self, job=None):
        statement = select(db.executions).order_by(db.executions.c.id.desc()).limit(200)
        if job is not None:
            statement = statement.where(db.executions.c.job == job)
        async with self.reader() as conn:
            return (await conn.execute(statement)).mappings().all()

    async def migrate(self, *, create_schema=False):
        async with self.engine.begin() as conn:
            if create_schema:
                await conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{self.schema}"'))

            def migrate(connection):
                cfg = Config()
                cfg.set_main_option(
                    "script_location", str(Path(__file__).parent / "postgres_migrations")
                )
                cfg.attributes["connection"] = connection
                command.upgrade(cfg, "head")

            await conn.run_sync(migrate)

    @asynccontextmanager
    async def opened(self, *, write=False):
        try:
            from .local_postgres import ensure_running

            await asyncio.to_thread(ensure_running, self.url)
            if write:
                self._lease = await self.engine.connect()
                held = await self._lease.scalar(
                    text("SELECT pg_try_advisory_lock(hashtext(:schema))"), {"schema": self.schema}
                )
                await self._lease.commit()
                if not held:
                    await self._lease.close()
                    self._lease = None
                    raise ValueError("Ya hay un motor usando este espacio de base de datos.")
                self._write_enabled = True
            async with self.reader() as conn:
                revision = await conn.scalar(text("SELECT version_num FROM alembic_version"))
                if revision != "p003":
                    raise ValueError("Aplicá las migraciones PostgreSQL antes de iniciar.")
            yield self
        finally:
            self._write_enabled = False
            if self._lease is not None:
                try:
                    with suppress(DBAPIError):
                        await self._lease.execute(
                            text("SELECT pg_advisory_unlock(hashtext(:schema))"),
                            {"schema": self.schema},
                        )
                        await self._lease.commit()
                finally:
                    await self._lease.close()
                    self._lease = None
            await self.engine.dispose()

    @asynccontextmanager
    async def transaction(self):
        if not self._write_enabled:
            raise RuntimeError("Abrí el espacio con escritura antes de modificarlo.")
        try:
            async with self._writer:
                await self._check_lease()
                async with self.engine.begin() as conn:
                    await conn.execute(
                        text("SELECT pg_advisory_xact_lock(hashtext(:scope))"),
                        {"scope": self.schema + ":write"},
                    )
                    yield conn
        except IntegrityError as error:
            raise ValueError(
                "La operación viola una relación o el límite de tres casos."
            ) from error
        except DBAPIError:
            raise StorageUnavailable("El almacenamiento está temporalmente inaccesible") from None

    async def _check_lease(self):
        if self._lease is not None and (self._lease.invalidated or self._lease.closed):
            await self._lease.close()
            self._lease = None
        if self._lease is not None:
            try:
                await self._lease.execute(text("SELECT 1"))
                await self._lease.commit()
                return
            except DBAPIError:
                with suppress(DBAPIError):
                    await self._lease.close()
                self._lease = None
        from .local_postgres import ensure_running

        await asyncio.to_thread(ensure_running, self.url)
        self._lease = await self.engine.connect()
        held = await self._lease.scalar(
            text("SELECT pg_try_advisory_lock(hashtext(:schema))"), {"schema": self.schema}
        )
        await self._lease.commit()
        if not held:
            await self._lease.close()
            self._lease = None
            raise StorageUnavailable("Otro motor tiene el control de este espacio.")

    async def _put(self, conn, table, conditions, values):
        identifier = await conn.scalar(
            select(table.c[next(iter(table.primary_key.columns)).name]).where(*conditions)
        )
        if identifier is not None:
            return identifier
        return await conn.scalar(
            insert(table).values(**values).returning(next(iter(table.primary_key.columns)))
        )

    async def configure(self, config: Configuration):
        Configuration.model_validate(config.model_dump())
        async with self.transaction() as conn:
            now = _iso(utcnow())
            previous = await self.configuration(conn)
            for source in config.sources:
                if source.created_at is None:
                    old = (
                        next((s for s in previous.sources if s.id == source.id), None)
                        if previous
                        else None
                    )
                    if old:
                        first = await conn.scalar(
                            select(func.min(db.executions.c.started)).where(
                                db.executions.c.job.in_(
                                    [j.id for j in config.jobs if j.source == source.id]
                                )
                            )
                        )
                        source.created_at = old.created_at or first
                        source.creation_basis = (
                            old.creation_basis
                            if old.created_at
                            else "observed"
                            if first
                            else "unknown"
                        )
                    else:
                        source.created_at, source.creation_basis = now, "recorded"
            existing = set((await conn.execute(select(db.cases.c.id))).scalars())
            # Legacy configurations are explicitly mapped into cases once.
            for index, (name, specs) in enumerate(config.rule_sets.items()):
                if name.startswith("__"):
                    continue
                if name not in existing:
                    active = index < 3 and len(config.rule_sets) <= 3
                    await conn.execute(
                        insert(db.cases).values(
                            id=name,
                            subject=name,
                            slot=index + 1 if active else None,
                            state="running" if active else "archived",
                            created=now,
                            changed=now,
                        )
                    )
                    await conn.execute(insert(db.white_lists).values(case_id=name, name=name))
                await self._revision(conn, name, specs)
            # Configuration edits never remove historical cases or evidence.
            for job in config.jobs:
                old = next((j for j in previous.jobs if j.id == job.id), None) if previous else None
                if old is None:
                    await conn.execute(
                        insert(db.runtime).values(
                            job=job.id,
                            enabled=int(job.enabled),
                            paused=0,
                            interval_s=job.interval_s,
                            state="SCHEDULED" if job.enabled else "DISABLED",
                        )
                    )
                else:
                    changes = {"enabled": int(job.enabled), "interval_s": job.interval_s}
                    old_source = next(s for s in previous.sources if s.id == old.source)
                    new_source = next(s for s in config.sources if s.id == job.source)
                    if old_source != new_source or previous.rule_sets.get(
                        old.rule_set
                    ) != config.rule_sets.get(job.rule_set):
                        changes["checkpoint"] = None
                    await conn.execute(
                        update(db.runtime).where(db.runtime.c.job == job.id).values(**changes)
                    )
                if (
                    job.rule_set in config.rule_sets
                    and not job.rule_set.startswith("__")
                    and (old is None or job.rule_set not in existing)
                ):
                    await self._put(
                        conn,
                        db.case_sources,
                        [
                            db.case_sources.c.case_id == job.rule_set,
                            db.case_sources.c.source == job.source,
                        ],
                        {"case_id": job.rule_set, "source": job.source},
                    )
            await conn.execute(
                delete(db.runtime).where(db.runtime.c.job.not_in([j.id for j in config.jobs]))
            )
            await conn.execute(delete(db.configuration).where(db.configuration.c.id == 1))
            await conn.execute(
                insert(db.configuration).values(id=1, payload=config.model_dump_json())
            )
            await self._audit(conn, "ConfigApplied")

    async def _revision(self, conn, case_id, specs):
        definition = [s.model_dump() if isinstance(s, RuleSpec) else s for s in specs]
        latest = (
            (
                await conn.execute(
                    select(db.list_revisions)
                    .where(db.list_revisions.c.case_id == case_id)
                    .order_by(db.list_revisions.c.created.desc())
                    .limit(1)
                )
            )
            .mappings()
            .first()
        )
        if latest and latest.definition == definition:
            return latest.id
        key = uuid4().hex + uuid4().hex
        await self._put(
            conn,
            db.list_revisions,
            [db.list_revisions.c.id == key],
            {"id": key, "case_id": case_id, "definition": definition, "created": _iso(utcnow())},
        )
        for spec in definition:
            rule = RuleSpec.model_validate(spec).compile()
            await self._put(
                conn,
                db.rule_versions,
                [db.rule_versions.c.revision == rule.revision],
                {"revision": rule.revision, "rule_id": rule.id, "definition": asdict(rule)},
            )
        return key

    async def cases(self, *, operational_only=False):
        async with self.reader() as conn:
            statement = select(db.cases).order_by(db.cases.c.created, db.cases.c.id)
            if operational_only:
                statement = statement.where(db.cases.c.state != "archived")
            rows = [dict(r) for r in (await conn.execute(statement)).mappings()]
            for row in rows:
                revision = (
                    (
                        await conn.execute(
                            select(db.list_revisions)
                            .where(db.list_revisions.c.case_id == row["id"])
                            .order_by(db.list_revisions.c.created.desc())
                            .limit(1)
                        )
                    )
                    .mappings()
                    .first()
                )
                row["revision"] = revision["id"] if revision else None
                row["rules"] = revision["definition"] if revision else []
                row["sources"] = list(
                    (
                        await conn.execute(
                            select(db.case_sources.c.source).where(
                                db.case_sources.c.case_id == row["id"]
                            )
                        )
                    ).scalars()
                )
                row["captures"] = await conn.scalar(
                    select(func.count(func.distinct(db.message_sources.c.identity)))
                    .select_from(db.evaluations.join(db.message_sources))
                    .where(db.evaluations.c.case_id == row["id"])
                )
            return rows

    async def save_case(self, *, subject, case_id=None, state="running", sources=None, rules=None):
        subject = subject.strip()
        if not subject or len(subject) > 120 or state not in {"running", "paused", "archived"}:
            raise ValueError("Indicá un asunto de hasta 120 caracteres y un estado válido.")
        case_id = case_id or "caso-" + uuid4().hex[:12]
        specs = [RuleSpec.model_validate(s) for s in rules] if rules is not None else None
        if specs is not None and (len(specs) > 100 or len({s.id for s in specs}) != len(specs)):
            raise ValueError("Cada lista admite hasta 100 reglas con IDs únicos.")
        async with self.transaction() as conn:
            config = await self.configuration(conn)
            if config is None:
                raise ValueError("Aplicá primero una configuración.")
            if sources is not None and set(sources) - {s.id for s in config.sources}:
                raise ValueError("Alguna fuente no existe en este espacio.")
            old = (
                (await conn.execute(select(db.cases).where(db.cases.c.id == case_id)))
                .mappings()
                .first()
            )
            slot = old["slot"] if old and old["slot"] else None
            if state == "archived":
                slot = None
            elif slot is None:
                used = set(
                    (
                        await conn.execute(
                            select(db.cases.c.slot).where(db.cases.c.slot.is_not(None))
                        )
                    ).scalars()
                )
                slot = next((n for n in range(1, 4) if n not in used), None)
                if slot is None:
                    raise ValueError(
                        "Solo se admiten tres casos operativos. Archivá uno para continuar."
                    )
            values = {"subject": subject, "slot": slot, "state": state, "changed": _iso(utcnow())}
            if old:
                await conn.execute(
                    update(db.cases).where(db.cases.c.id == case_id).values(**values)
                )
                await conn.execute(
                    update(db.white_lists)
                    .where(db.white_lists.c.case_id == case_id)
                    .values(name=subject)
                )
            else:
                await conn.execute(
                    insert(db.cases).values(id=case_id, created=_iso(utcnow()), **values)
                )
                await conn.execute(insert(db.white_lists).values(case_id=case_id, name=subject))
            await conn.execute(
                insert(db.case_history).values(
                    case_id=case_id, subject=subject, state=state, at=_iso(utcnow())
                )
            )
            if specs is not None:
                await self._revision(conn, case_id, specs)
                config.rule_sets[case_id] = specs
            elif case_id not in config.rule_sets:
                config.rule_sets[case_id] = []
                await self._revision(conn, case_id, [])
            if sources is not None:
                await conn.execute(
                    delete(db.case_sources).where(db.case_sources.c.case_id == case_id)
                )
                for source in dict.fromkeys(sources):
                    await conn.execute(
                        insert(db.case_sources).values(case_id=case_id, source=source)
                    )
            await conn.execute(
                update(db.configuration)
                .where(db.configuration.c.id == 1)
                .values(payload=config.model_dump_json())
            )
            # Selection by connectors must be repeated against the union of active lists.
            await conn.execute(update(db.runtime).values(checkpoint=None))
            await self._audit(conn, "CaseChanged", case_id)
        return case_id

    async def case_history(self, case_id):
        async with self.reader() as conn:
            return {
                "subjects": [
                    dict(r)
                    for r in (
                        await conn.execute(
                            select(db.case_history).where(db.case_history.c.case_id == case_id)
                        )
                    ).mappings()
                ],
                "revisions": [
                    dict(r)
                    for r in (
                        await conn.execute(
                            select(db.list_revisions)
                            .where(db.list_revisions.c.case_id == case_id)
                            .order_by(db.list_revisions.c.created)
                        )
                    ).mappings()
                ],
            }

    async def equivalent_sources(self, source):
        from echoscope.domain.capture_identity import capture_identity

        config = await self.configuration()
        current = next((s for s in config.sources if s.id == source), None)
        return {
            s.id
            for s in config.sources
            if current and capture_identity(s) == capture_identity(current)
        }

    async def source_rules(self, source):
        equivalents = await self.equivalent_sources(source)
        rows = [
            c
            for c in await self.cases(operational_only=True)
            if c["state"] == "running" and equivalents.intersection(c["sources"])
        ]
        return tuple(
            {
                r.revision: r
                for c in rows
                for s in c["rules"]
                for r in [RuleSpec.model_validate(s).compile()]
            }.values()
        )

    async def source_active(self, source):
        equivalents = await self.equivalent_sources(source)
        async with self.reader() as conn:
            return bool(
                await conn.scalar(
                    select(db.cases.c.id)
                    .join(db.case_sources)
                    .where(db.case_sources.c.source.in_(equivalents), db.cases.c.state == "running")
                    .limit(1)
                )
            )

    async def _evaluate(
        self, conn, observation, case, message, *, mode="capture", revision=None, matches=None
    ):
        specs = case["rules"]
        revision = revision or await self._revision(conn, case["id"], specs)
        found = (
            matches
            if matches is not None
            else evaluate(message.text, tuple(RuleSpec.model_validate(s).compile() for s in specs))
        )
        existing = await conn.scalar(
            select(db.evaluations.c.id).where(
                db.evaluations.c.case_id == case["id"],
                db.evaluations.c.observation == observation,
                db.evaluations.c.list_revision == revision,
                db.evaluations.c.mode == mode,
            )
        )
        if existing:
            return existing
        now = _iso(utcnow())
        eid = await conn.scalar(
            insert(db.evaluations)
            .values(
                case_id=case["id"],
                observation=observation,
                list_revision=revision,
                mode=mode,
                evaluated_at=now,
                review_key=uuid4().hex + uuid4().hex,
            )
            .returning(db.evaluations.c.id)
        )
        review_key = sha256(f"evaluation:{case['id']}:{eid}".encode()).hexdigest()
        await conn.execute(
            update(db.evaluations).where(db.evaluations.c.id == eid).values(review_key=review_key)
        )
        grouped = {}
        for match in found:
            grouped.setdefault(match.rule_revision, []).append(match)
        for rule, items in grouped.items():
            aid = await conn.scalar(
                insert(db.alerts)
                .values(
                    observation=observation,
                    evaluation=eid,
                    rule=rule,
                    severity=str(items[0].severity),
                    priority=items[0].priority,
                    confirmed=int(any(m.confirmed for m in items)),
                )
                .returning(db.alerts.c.id)
            )
            for m in items:
                await conn.execute(
                    insert(db.match_occurrences).values(
                        alert=aid, start=m.start, end=m.end, term=m.term, method=m.method
                    )
                )
            if any(m.confirmed for m in items):
                await self._event(
                    conn, "AlertRaised", None, detail=str(aid), observation=observation
                )
        return eid

    async def resolve_message(self, conn, message):
        identity = record_identity(message)
        platform = (
            "platform:"
            + sha256(
                json.dumps([message.origin, message.external_id], ensure_ascii=False).encode()
            ).hexdigest()
        )
        canonical = "publication:" + identity
        mid = await conn.scalar(
            select(db.messages.c.id).where(
                db.messages.c.origin == message.origin,
                db.messages.c.external_id == message.external_id,
            )
        )
        if mid is None:
            mid = await conn.scalar(
                select(db.message_aliases.c.message).where(db.message_aliases.c.key == platform)
            )
        if mid is None:
            mid = await conn.scalar(
                select(db.message_aliases.c.message).where(db.message_aliases.c.key == canonical)
            )
        if mid is None:
            mid = await self._put(
                conn,
                db.messages,
                [db.messages.c.identity == identity],
                {
                    "origin": message.origin,
                    "external_id": message.external_id,
                    "identity": identity,
                },
            )
        for key in (platform, canonical):
            await self._put(
                conn,
                db.message_aliases,
                [db.message_aliases.c.key == key],
                {"key": key, "message": mid},
            )
        stable = await conn.scalar(select(db.messages.c.identity).where(db.messages.c.id == mid))
        return mid, stable

    async def _observe(self, conn, snapshot, execution_id, observations):
        from echoscope.domain.capture_identity import capture_identity

        config = await self.configuration(conn)
        equivalents = {
            s.id for s in config.sources if capture_identity(s) == capture_identity(snapshot.source)
        }
        cases = (
            (
                await conn.execute(
                    select(db.cases)
                    .join(db.case_sources)
                    .where(db.case_sources.c.source.in_(equivalents), db.cases.c.state == "running")
                    .distinct()
                )
            )
            .mappings()
            .all()
        )
        prepared = []
        for row in cases:
            revision = (
                (
                    await conn.execute(
                        select(db.list_revisions)
                        .where(db.list_revisions.c.case_id == row.id)
                        .order_by(db.list_revisions.c.created.desc())
                        .limit(1)
                    )
                )
                .mappings()
                .one()
            )
            prepared.append({"id": row.id, "rules": revision.definition, "revision": revision.id})
        added = 0
        for item in observations:
            message = item.message
            mid, identity = await self.resolve_message(conn, message)
            digest = sha256(message.text.encode()).hexdigest()
            vid = await self._put(
                conn,
                db.message_versions,
                [db.message_versions.c.message == mid, db.message_versions.c.digest == digest],
                {"message": mid, "digest": digest, "body": message.text},
            )
            data = asdict(message)
            data.pop("text")
            for field in ("published_at", "captured_at"):
                data[field] = _iso(getattr(message, field))
            before = await conn.scalar(
                select(db.message_sources.c.id).where(
                    db.message_sources.c.source == snapshot.source.id,
                    db.message_sources.c.version == vid,
                )
            )
            sid = await self._put(
                conn,
                db.message_sources,
                [
                    db.message_sources.c.source == snapshot.source.id,
                    db.message_sources.c.version == vid,
                ],
                {
                    "job": snapshot.job.id,
                    "source": snapshot.source.id,
                    "version": vid,
                    "identity": identity,
                    "metadata": data,
                    "captured": _iso(message.captured_at),
                    "expires": "9999-12-31T00:00:00+00:00",
                },
            )
            added += before is None
            for case in prepared:
                # Repeated polls after a list edit do not silently reevaluate old evidence.
                prior = await conn.scalar(
                    select(db.evaluations.c.id)
                    .where(
                        db.evaluations.c.observation == sid,
                        db.evaluations.c.case_id == case["id"],
                        db.evaluations.c.mode == "capture",
                    )
                    .limit(1)
                )
                if not prior:
                    await self._evaluate(conn, sid, case, message, revision=case["revision"])
        return added

    async def reevaluate(self, case_id, revision, start, end):
        if start > end:
            raise ValueError("Revisá el intervalo de reevaluación.")
        async with self.transaction() as conn:
            rev = (
                (
                    await conn.execute(
                        select(db.list_revisions).where(
                            db.list_revisions.c.id == revision,
                            db.list_revisions.c.case_id == case_id,
                        )
                    )
                )
                .mappings()
                .first()
            )
            if not rev:
                raise ValueError("La revisión no pertenece al caso.")
            rows = (
                (
                    await conn.execute(
                        select(db.message_sources, db.message_versions.c.body)
                        .join(db.message_versions)
                        .where(
                            db.message_sources.c.captured >= start,
                            db.message_sources.c.captured < end,
                            db.message_sources.c.id.in_(
                                select(db.evaluations.c.observation).where(
                                    db.evaluations.c.case_id == case_id
                                )
                            ),
                        )
                        .order_by(db.message_sources.c.id)
                    )
                )
                .mappings()
                .all()
            )
            for row in rows:
                await self._evaluate(
                    conn,
                    row.id,
                    {"id": case_id, "rules": rev.definition},
                    self._message(row),
                    mode="retrospective",
                    revision=revision,
                )
            await self._audit(conn, "CaseReevaluated", case_id)
            return len(rows)

    @staticmethod
    def _message(row):
        data = dict(row["metadata"])
        data["kind"] = Kind(data["kind"])
        for field in ("published_at", "captured_at"):
            data[field] = _date(data.get(field))
        return Message(text=row["body"], **data)

    async def messages(self, query: HistoryQuery, *, review_state=None, tone=None):
        s, e, v, a = db.message_sources, db.evaluations, db.message_versions, db.alerts
        statement = select(
            s,
            v.c.body,
            e.c.id.label("eid"),
            e.c.case_id,
            e.c.list_revision,
            e.c.mode,
            e.c.evaluated_at,
            func.coalesce(db.alert_reviews.c.state, "open").label("review_state"),
        )
        statement = statement.select_from(
            s.join(v).join(e).outerjoin(db.alert_reviews, db.alert_reviews.c.item == e.c.review_key)
        )
        if query.evaluated_until is not None:
            statement = statement.where(e.c.evaluated_at <= _iso(query.evaluated_until))
        for col, value, op in (
            (e.c.case_id, query.case_id, "eq"),
            (e.c.list_revision, query.list_revision, "eq"),
            (s.c.job, query.job_id, "eq"),
            (s.c.source, query.source_id, "eq"),
            (s.c.captured, _iso(query.since), "ge"),
            (s.c.captured, _iso(query.until), "le"),
            (e.c.id, query.before, "lt"),
            (e.c.id, query.after, "gt"),
        ):
            if value is not None:
                statement = statement.where(
                    {
                        "eq": col.__eq__,
                        "ge": col.__ge__,
                        "le": col.__le__,
                        "lt": col.__lt__,
                        "gt": col.__gt__,
                    }[op](value)
                )
        if not query.include_history:
            # Latest retained text version for each identity, scoped to the case.
            other = s.alias("newer_capture")
            other_e = e.alias("newer_evaluation")
            newer = (
                select(other.c.id)
                .join(other_e, other_e.c.observation == other.c.id)
                .where(
                    other.c.identity == s.c.identity,
                    other.c.id > s.c.id,
                    other_e.c.case_id.is_not_distinct_from(e.c.case_id),
                )
                .correlate(s, e)
            )
            if query.until is not None:
                newer = newer.where(other.c.captured <= _iso(query.until))
            if query.evaluated_until is not None:
                newer = newer.where(other_e.c.evaluated_at <= _iso(query.evaluated_until))
            statement = statement.where(~newer.exists())
        if query.matches_only:
            statement = statement.where(
                select(a.c.id).where(a.c.evaluation == e.c.id, a.c.confirmed == 1).exists()
            )
        if query.review_only:
            statement = statement.where(
                select(a.c.id)
                .join(db.match_occurrences)
                .where(a.c.evaluation == e.c.id, db.match_occurrences.c.method == "review")
                .exists()
            )
        if query.severity:
            statement = statement.where(
                select(a.c.id)
                .where(
                    a.c.evaluation == e.c.id,
                    a.c.severity == str(query.severity),
                    a.c.confirmed == 1,
                )
                .exists()
            )
        if review_state:
            statement = statement.where(
                func.coalesce(db.alert_reviews.c.state, "open") == review_state
            )
        elif not query.include_history:
            statement = statement.where(
                func.coalesce(db.alert_reviews.c.state, "open") != "dismissed"
            )
        statement = statement.order_by(e.c.id.asc() if query.after is not None else e.c.id.desc())
        results, offset = [], 0
        async with self.reader() as conn:
            # Python Unicode matching deliberately preserves the SQLite casefold/tone semantics.
            while len(results) < query.limit:
                rows = (await conn.execute(statement.limit(500).offset(offset))).mappings().all()
                if not rows:
                    break
                offset += len(rows)
                hits = (
                    (
                        await conn.execute(
                            select(
                                db.match_occurrences,
                                a.c.evaluation,
                                a.c.rule,
                                a.c.severity,
                                a.c.priority,
                                db.rule_versions.c.rule_id,
                                db.rule_versions.c.definition,
                            )
                            .select_from(
                                db.match_occurrences.join(
                                    a, a.c.id == db.match_occurrences.c.alert
                                ).join(db.rule_versions, db.rule_versions.c.revision == a.c.rule)
                            )
                            .where(a.c.evaluation.in_([row.eid for row in rows]))
                        )
                    )
                    .mappings()
                    .all()
                )
                by_evaluation = {}
                for hit in hits:
                    by_evaluation.setdefault(hit.evaluation, []).append(hit)
                for row in rows:
                    message = self._message(row)
                    event_at = message.published_at or message.captured_at
                    if (
                        (query.text and query.text.casefold() not in message.text.casefold())
                        or (query.kind and message.kind != query.kind)
                        or (query.exclude_kind and message.kind == query.exclude_kind)
                        or (
                            query.category
                            and category(message.kind, message.origin) != query.category
                        )
                        or (query.event_since and event_at < query.event_since)
                        or (query.event_until and event_at >= query.event_until)
                        or (tone and message_tone(message.text) != tone)
                    ):
                        continue
                    occurrences = by_evaluation.get(row.eid, [])
                    matches = tuple(
                        Match(
                            r.start,
                            r.end,
                            r.term,
                            r.rule_id,
                            r.rule,
                            Severity(r.severity),
                            r.priority,
                            r.method,
                            r.definition.get("phrase"),
                        )
                        for r in occurrences
                    )
                    results.append(
                        Result(
                            row.eid,
                            row.job,
                            row.source,
                            Observation(message, matches),
                            row.case_id,
                            row.eid,
                            row.list_revision,
                            row.mode,
                            row.evaluated_at,
                            row.identity,
                        )
                    )
                    if len(results) >= query.limit:
                        break
        return results

    async def all_results(self, query):
        from dataclasses import replace

        result = []
        query = replace(query, limit=500, before=None)
        while True:
            page = await self.messages(query)
            result.extend(page)
            if len(page) < query.limit:
                return result
            query = replace(query, before=page[-1].id)

    async def metrics(
        self,
        *,
        days=7,
        limit=5,
        source="",
        phrases=None,
        case_id=None,
        start=None,
        end=None,
        snapshot=None,
        timezone="UTC",
    ):
        now = snapshot or utcnow()
        since = start or now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
            days=days - 1
        )
        rows = await self.all_results(
            HistoryQuery(
                case_id=case_id,
                since=since,
                until=end or now,
                include_history=True,
                evaluated_until=now,
            )
        )
        rows = [r for r in rows if source.casefold() in r.source_id.casefold()]
        unique = {}
        words = {}
        for result in rows:
            message = result.observation.message
            key = result.publication_identity or record_identity(message)
            prior = unique.get(key)
            if prior is None or message.captured_at > prior.observation.message.captured_at:
                unique[key] = result
            for match in result.observation.matches:
                # Historical phrases remain visible even after a list edit.
                if match.confirmed:
                    words.setdefault(match.rule_revision, set()).add(key)
        async with self.reader() as conn:
            definitions = {
                r.revision: r.definition.get("phrase", r.rule_id)
                for r in (
                    await conn.execute(
                        select(db.rule_versions).where(db.rule_versions.c.revision.in_(list(words)))
                    )
                ).mappings()
            }
        grouped_words = {}
        for revision, identities in words.items():
            grouped_words.setdefault(definitions[revision], set()).update(identities)
        values = list(unique.values())

        def grouped(field):
            groups = {}
            for result in values:
                label = field(result)
                item = groups.setdefault(label, {"label": label, "value": 0, "last_at": ""})
                item["value"] += 1
                item["last_at"] = max(item["last_at"], _iso(result.observation.message.captured_at))
            return sorted(groups.values(), key=lambda x: (-x["value"], x["label"]))[:limit]

        zone = ZoneInfo(timezone)
        day_start = since.astimezone(zone).date()
        daily = Counter(
            r.observation.message.captured_at.astimezone(zone).date().isoformat() for r in values
        )
        count_days = max(1, ((end or now).astimezone(zone).date() - day_start).days + 1)
        return {
            "summary": {
                "total": len(values),
                "sources": len({r.source_id for r in values}),
                "last_at": max(
                    (_iso(r.observation.message.captured_at) for r in values), default=None
                ),
            },
            "sources": grouped(lambda r: r.source_id),
            "tones": grouped(lambda r: message_tone(r.observation.message.text)),
            "kinds": grouped(lambda r: str(r.observation.message.kind)),
            "resources": grouped(
                lambda r: (
                    r.observation.message.resource_title
                    or r.observation.message.title
                    or r.observation.message.resource_id
                    or r.source_id
                )
            ),
            "words": [
                {"label": phrase, "value": len(keys)}
                for phrase, keys in sorted(grouped_words.items(), key=lambda p: (-len(p[1]), p[0]))[
                    :limit
                ]
            ],
            "timeline": [
                {
                    "label": (day_start + timedelta(days=n)).isoformat(),
                    "value": daily[(day_start + timedelta(days=n)).isoformat()],
                }
                for n in range(count_days)
            ],
        }

    async def alert_reviews(self, keys):
        keys = list(keys)
        if not keys:
            return {}
        async with self.reader() as conn:
            return dict(
                (
                    await conn.execute(
                        select(db.alert_reviews.c.item, db.alert_reviews.c.state).where(
                            db.alert_reviews.c.item.in_(keys)
                        )
                    )
                ).all()
            )

    async def reviewable_keys(self, keys, case_id=None):
        conditions = [db.evaluations.c.review_key.in_(list(keys))]
        if case_id is not None:
            conditions.append(db.evaluations.c.case_id == case_id)
        async with self.reader() as conn:
            return set(
                (
                    await conn.execute(select(db.evaluations.c.review_key).where(*conditions))
                ).scalars()
            )

    async def set_alert_reviews(self, keys, state):
        if state not in {"open", "verified", "threat", "dismissed"}:
            raise ValueError("Estado no válido.")
        keys = list(keys)
        if any(not re.fullmatch(r"[a-f0-9]{64}", key) for key in keys):
            raise ValueError("Identificador de evaluación no válido.")
        async with self.transaction() as conn:
            for key in keys:
                await conn.execute(delete(db.alert_reviews).where(db.alert_reviews.c.item == key))
                await conn.execute(
                    insert(db.alert_reviews).values(item=key, state=state, changed=_iso(utcnow()))
                )
                await conn.execute(
                    insert(db.review_history).values(
                        item=key, state=state, at=_iso(utcnow()), actor=self.actor
                    )
                )
            await self._audit(conn, "AlertReviewChanged", state)

    async def discarded_identities(self):
        return set()

    async def suppress_records(self, identities):
        # Discarding is a reversible, case-scoped review decision, never a global block.
        return None

    async def purge(self, source=None):
        # Evidence belongs to a case until that case is explicitly deleted.
        return None

    def writer_available(self):
        return self._lease is not None

    async def delete_case(self, case_id, confirmation):
        if confirmation != case_id:
            raise ValueError("Confirmá el identificador del caso para eliminar su historial.")
        async with self.transaction() as conn:
            observations = list(
                (
                    await conn.execute(
                        select(db.evaluations.c.observation).where(
                            db.evaluations.c.case_id == case_id
                        )
                    )
                ).scalars()
            )
            versions = list(
                (
                    await conn.execute(
                        select(db.message_sources.c.version).where(
                            db.message_sources.c.id.in_(observations)
                        )
                    )
                ).scalars()
            )
            messages = list(
                (
                    await conn.execute(
                        select(db.message_versions.c.message).where(
                            db.message_versions.c.id.in_(versions)
                        )
                    )
                ).scalars()
            )
            keys = select(db.evaluations.c.review_key).where(db.evaluations.c.case_id == case_id)
            await conn.execute(delete(db.alert_reviews).where(db.alert_reviews.c.item.in_(keys)))
            await conn.execute(delete(db.review_history).where(db.review_history.c.item.in_(keys)))
            await conn.execute(delete(db.cases).where(db.cases.c.id == case_id))
            orphaned = select(db.message_sources.c.id).where(
                db.message_sources.c.id.in_(observations),
                ~select(db.evaluations.c.id)
                .where(db.evaluations.c.observation == db.message_sources.c.id)
                .exists(),
            )
            await conn.execute(delete(db.events).where(db.events.c.observation.in_(orphaned)))
            await conn.execute(
                delete(db.message_sources).where(db.message_sources.c.id.in_(orphaned))
            )
            await conn.execute(
                delete(db.message_versions).where(
                    db.message_versions.c.id.in_(versions),
                    ~select(db.message_sources.c.id)
                    .where(db.message_sources.c.version == db.message_versions.c.id)
                    .exists(),
                )
            )
            await conn.execute(
                delete(db.messages).where(
                    db.messages.c.id.in_(messages),
                    ~select(db.message_versions.c.id)
                    .where(db.message_versions.c.message == db.messages.c.id)
                    .exists(),
                )
            )
            config = await self.configuration(conn)
            if config:
                config.rule_sets.pop(case_id, None)
                # Keep source jobs operational under another list if available.
                for job in config.jobs:
                    if job.rule_set == case_id:
                        job.rule_set = next(iter(config.rule_sets), "__sin_caso__")
                config.rule_sets.setdefault("__sin_caso__", [])
                await conn.execute(
                    update(db.configuration)
                    .where(db.configuration.c.id == 1)
                    .values(payload=config.model_dump_json())
                )
            await self._audit(conn, "CaseDeleted", case_id)

    async def database_stats(self):
        async with self.reader() as conn:
            tables = (
                db.messages,
                db.message_versions,
                db.message_sources,
                db.alerts,
                db.executions,
                db.events,
            )
            counts = {
                t.name: await conn.scalar(select(func.count()).select_from(t)) for t in tables
            }
            oldest, newest = (
                await conn.execute(
                    select(
                        func.min(db.message_sources.c.captured),
                        func.max(db.message_sources.c.captured),
                    )
                )
            ).one()
            size = await conn.scalar(text("SELECT pg_database_size(current_database())"))
        return {
            "engine": "PostgreSQL",
            "path": f"{self.url.host}:{self.url.port or 5432}/{self.url.database}/{self.schema}",
            "counts": counts,
            "kinds": {},
            "oldest": oldest,
            "newest": newest,
            "checked_at": _iso(utcnow()),
            "logical_bytes": size,
            "database_bytes": size,
            "total_file_bytes": size,
            "wal_bytes": 0,
            "shm_bytes": 0,
            "reusable_bytes": 0,
            "disk_free_bytes": None,
            "disk_total_bytes": None,
        }

    async def cleanup_plan(self, cutoff, only_unmatched):
        return {
            "cutoff": cutoff,
            "max_id": 0,
            "only_unmatched": only_unmatched,
            "captures": 0,
            "alerts": 0,
            "technical_events": 0,
            "detail": "La evidencia se conserva hasta eliminar explícitamente su caso.",
        }

    async def cleanup_before(self, plan):
        return {"removed": 0, "events_removed": 0, "executions_removed": 0, "compacted": False}
