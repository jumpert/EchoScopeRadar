"""Read-only, transactional import of legacy schemas 001-005 without running upgrades."""

import json
import sqlite3
from dataclasses import fields
from hashlib import sha256
from pathlib import Path

from sqlalchemy import func, insert, select

from echoscope.application.config import Configuration
from echoscope.domain.identity import alert_identity, record_identity
from echoscope.domain.models import Message, utcnow

from . import relational_schema as db
from .sqlite import _date, _iso


def read_snapshot(path):
    path = Path(path).resolve(strict=True)
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as source:
        source.row_factory = sqlite3.Row
        source.execute("BEGIN")
        names = {r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"configuration", "messages", "message_versions", "message_sources"} <= names:
            raise ValueError("El archivo no es una base operativa EchoScope reconocida.")
        rows = {
            name: [dict(r) for r in source.execute(f'SELECT * FROM "{name}" ORDER BY rowid')]
            for name in names
            if name in db.metadata.tables or name == "alembic_version"
        }
        source.rollback()
    canonical = json.dumps(rows, sort_keys=True, ensure_ascii=False, default=str).encode()
    return rows, sha256(canonical).hexdigest()


async def import_sqlite(store, path):
    rows, fingerprint = read_snapshot(path)
    async with store.reader() as conn:
        previous = await conn.scalar(
            select(db.imports.c.manifest).where(db.imports.c.fingerprint == fingerprint)
        )
        if previous:
            return previous | {"already_imported": True}
        if await conn.scalar(
            select(func.count()).select_from(db.message_sources)
        ) or await store.configuration(conn):
            raise ValueError(
                "La importación requiere un espacio destino vacío; creá otro esquema para ensayar."
            )
    config = Configuration.model_validate_json(rows["configuration"][0]["payload"])
    # Import all facts and configuration in one transaction; configure nested below is avoided.
    now = _iso(utcnow())
    manifest = {
        "fingerprint": fingerprint,
        "source_counts": {k: len(v) for k, v in rows.items()},
        "unknown_provenance": 0,
        "version_hashes_verified": 0,
        "already_imported": False,
    }
    async with store.transaction() as conn:
        if await store.configuration(conn):
            raise ValueError("El destino dejó de estar vacío.")
        await conn.execute(insert(db.configuration).values(id=1, payload=config.model_dump_json()))
        for index, (name, specs) in enumerate(config.rule_sets.items()):
            active = len(config.rule_sets) <= 3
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
            await store._revision(conn, name, specs)
        for job in config.jobs:
            await store._put(
                conn,
                db.case_sources,
                [db.case_sources.c.case_id == job.rule_set, db.case_sources.c.source == job.source],
                {"case_id": job.rule_set, "source": job.source},
            )
        for rule in rows.get("rule_versions", []):
            await store._put(
                conn,
                db.rule_versions,
                [db.rule_versions.c.revision == rule["revision"]],
                rule | {"definition": json.loads(rule["definition"])},
            )
        old_messages = {r["id"]: r for r in rows["messages"]}
        old_versions = {r["id"]: r for r in rows["message_versions"]}
        source_map, evaluation_map = {}, {}
        jobs = {j.id: j for j in config.jobs}
        reviews = {r["item"]: r for r in rows.get("alert_reviews", [])}
        accepted_fields = {f.name for f in fields(Message)} - {"text"}
        for capture in rows["message_sources"]:
            version = old_versions[capture["version"]]
            original = old_messages[version["message"]]
            digest = sha256(version["body"].encode()).hexdigest()
            if digest != version["digest"]:
                raise ValueError(
                    f"Hash de texto inconsistente en versión {version['id']}; importación cancelada."
                )
            manifest["version_hashes_verified"] += 1
            data = json.loads(capture["metadata"])
            data.setdefault("captured_at", capture["captured"])
            message = Message(
                text=version["body"],
                **{
                    k: (_date(v) if k in {"captured_at", "published_at"} else v)
                    for k, v in data.items()
                    if k in accepted_fields
                },
            )
            mid, identity = await store.resolve_message(conn, message)
            vid = await store._put(
                conn,
                db.message_versions,
                [db.message_versions.c.message == mid, db.message_versions.c.digest == digest],
                {"message": mid, "digest": digest, "body": version["body"]},
            )
            sid = await conn.scalar(
                insert(db.message_sources)
                .values(
                    job=capture["job"],
                    source=capture["source"],
                    version=vid,
                    identity=identity,
                    metadata=data,
                    captured=_iso(_date(capture["captured"])),
                    expires="9999-12-31T00:00:00+00:00",
                )
                .returning(db.message_sources.c.id)
            )
            source_map[capture["id"]] = sid
            # The old configuration cannot prove the list membership at capture time.
            # Preserve a known current job's case but explicitly leave list revision unknown.
            case_id = jobs[capture["job"]].rule_set if capture["job"] in jobs else None
            if case_id is None:
                case_id = "historico-" + fingerprint[:12]
                if not await conn.scalar(select(db.cases.c.id).where(db.cases.c.id == case_id)):
                    await conn.execute(
                        insert(db.cases).values(
                            id=case_id,
                            subject="Histórico sin caso identificado",
                            slot=None,
                            state="archived",
                            created=now,
                            changed=now,
                        )
                    )
                    await conn.execute(
                        insert(db.white_lists).values(
                            case_id=case_id, name="Histórico sin caso identificado"
                        )
                    )
                    await store._revision(conn, case_id, [])
                await store._put(
                    conn,
                    db.case_sources,
                    [
                        db.case_sources.c.case_id == case_id,
                        db.case_sources.c.source == capture["source"],
                    ],
                    {"case_id": case_id, "source": capture["source"]},
                )
            eid = await conn.scalar(
                insert(db.evaluations)
                .values(
                    case_id=case_id,
                    observation=sid,
                    list_revision=None,
                    mode="imported_unknown",
                    evaluated_at=now,
                    review_key=sha256(f"import:{fingerprint}:{capture['id']}".encode()).hexdigest(),
                )
                .returning(db.evaluations.c.id)
            )
            from sqlalchemy import update

            key = sha256(f"evaluation:{case_id}:{eid}".encode()).hexdigest()
            await conn.execute(
                update(db.evaluations).where(db.evaluations.c.id == eid).values(review_key=key)
            )
            evaluation_map[capture["id"]] = eid
            manifest["unknown_provenance"] += 1
            legacy_key = alert_identity(
                capture["job"], original["origin"], original["external_id"], version["body"]
            )
            if legacy_key in reviews:
                review = reviews[legacy_key]
                await conn.execute(
                    insert(db.alert_reviews).values(
                        item=key, state=review["state"], changed=review["changed"]
                    )
                )
                await conn.execute(
                    insert(db.review_history).values(
                        item=key,
                        state=review["state"],
                        at=review["changed"],
                        actor="legacy_unknown",
                    )
                )
        alert_map = {}
        for alert in rows.get("alerts", []):
            if alert["observation"] not in source_map:
                raise ValueError("La base origen contiene una alerta huérfana.")
            aid = await conn.scalar(
                insert(db.alerts)
                .values(
                    observation=source_map[alert["observation"]],
                    evaluation=evaluation_map[alert["observation"]],
                    rule=alert["rule"],
                    severity=alert["severity"],
                    priority=alert["priority"],
                    confirmed=alert.get("confirmed", 1),
                )
                .returning(db.alerts.c.id)
            )
            alert_map[alert["id"]] = aid
        for hit in rows.get("match_occurrences", []):
            await conn.execute(
                insert(db.match_occurrences).values(
                    **(
                        hit
                        | {"alert": alert_map[hit["alert"]], "method": hit.get("method", "exact")}
                    )
                )
            )
        execution_map = {}
        referenced_versions = {r["version"] for r in rows["message_sources"]}
        for old_id, version in old_versions.items():
            if old_id in referenced_versions:
                continue
            original = old_messages[version["message"]]
            digest = sha256(version["body"].encode()).hexdigest()
            if digest != version["digest"]:
                raise ValueError(f"Hash de texto inconsistente en versión {old_id}.")
            manifest["version_hashes_verified"] += 1
            mid = await conn.scalar(
                select(db.messages.c.id).where(
                    db.messages.c.origin == original["origin"],
                    db.messages.c.external_id == original["external_id"],
                )
            )
            if mid is None:
                from types import SimpleNamespace

                identity = record_identity(
                    SimpleNamespace(
                        kind="COMMENT",
                        origin=original["origin"],
                        external_id=original["external_id"],
                        url=None,
                    )
                )
                mid = await store._put(
                    conn,
                    db.messages,
                    [db.messages.c.identity == identity],
                    {
                        "origin": original["origin"],
                        "external_id": original["external_id"],
                        "identity": identity,
                    },
                )
            await store._put(
                conn,
                db.message_versions,
                [db.message_versions.c.message == mid, db.message_versions.c.digest == digest],
                {"message": mid, "digest": digest, "body": version["body"]},
            )
        for row in rows.get("executions", []):
            old_id = row.pop("id")
            execution_map[old_id] = await conn.scalar(
                insert(db.executions).values(**row).returning(db.executions.c.id)
            )
        for row in rows.get("events", []):
            row.pop("id")
            row["observation"] = source_map.get(row.get("observation"))
            row["execution"] = execution_map.get(row.get("execution"))
            if row["kind"] == "AlertRaised" and str(row.get("detail", "")).isdigit():
                row["detail"] = str(alert_map.get(int(row["detail"]), row["detail"]))
            await conn.execute(insert(db.events).values(**row))
        for name in ("runtime", "desktop_settings", "audit_events", "discarded_records"):
            for row in rows.get(name, []):
                if name == "audit_events":
                    row.pop("id")
                await conn.execute(insert(db.metadata.tables[name]).values(**row))
        manifest["target_counts"] = {
            t.name: await conn.scalar(select(func.count()).select_from(t))
            for t in (
                db.messages,
                db.message_versions,
                db.message_sources,
                db.evaluations,
                db.alerts,
                db.match_occurrences,
            )
        }
        if (
            manifest["target_counts"]["alerts"] != len(rows.get("alerts", []))
            or manifest["target_counts"]["message_sources"] != len(rows["message_sources"])
            or manifest["target_counts"]["match_occurrences"]
            != len(rows.get("match_occurrences", []))
        ):
            raise ValueError("La verificación de alertas importadas falló.")
        await conn.execute(
            insert(db.imports).values(fingerprint=fingerprint, manifest=manifest, at=now)
        )
        await store._audit(conn, "SQLiteImported", fingerprint)
    return manifest
