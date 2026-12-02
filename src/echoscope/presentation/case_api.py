"""Case and intelligence endpoints; all access uses the authenticated workspace store."""

import json
import re
from datetime import timedelta
from uuid import uuid4

from aiohttp import web
from pydantic import Field
from sqlalchemy import select

from echoscope.application import ai_runs
from echoscope.application import intelligence as ai
from echoscope.application.config import RuleSpec, StrictModel
from echoscope.domain.models import utcnow
from echoscope.storage import relational_schema as db


class CaseInput(StrictModel):
    case_id: str | None = Field(default=None, max_length=64)
    subject: str = Field(min_length=1, max_length=120)
    state: str = "running"
    sources: list[str] | None = Field(default=None, max_length=100)
    lines: list[str] | None = Field(default=None, max_length=100)


def parse_rules(lines, prior):
    old = {s["phrase"].casefold(): s for s in prior}
    result, seen = [], set()
    from uuid import uuid4

    for line in lines:
        phrase, *aliases = [p.strip() for p in line.split("|")]
        if not phrase or phrase.casefold() in seen:
            continue
        seen.add(phrase.casefold())
        value = old.get(phrase.casefold(), {"id": "regla-" + uuid4().hex[:12]})
        result.append(
            RuleSpec.model_validate(
                value
                | {
                    "phrase": phrase,
                    "aliases": list(dict.fromkeys(a for a in aliases if a)),
                    "detect_variants": True,
                }
            ).model_dump()
        )
    return result


async def change_case(service, data):
    fields = CaseInput.model_validate(data)
    current = next((c for c in await service.store.cases() if c["id"] == fields.case_id), None)
    if fields.case_id and not current:
        raise ValueError("El caso no existe en este espacio.")
    rules = (
        parse_rules(fields.lines, current["rules"] if current else [])
        if fields.lines is not None
        else None
    )
    async with service.guard:
        identifier = await service.store.save_case(
            subject=fields.subject,
            case_id=fields.case_id,
            state=fields.state,
            sources=fields.sources,
            rules=rules,
        )
        if service.radar:
            await service.radar.reload_cases()
    return identifier


async def cases_endpoint(request):
    state, service = request["workspace"], request["workspace"].service
    store = service.store
    if not getattr(store, "external", False):
        raise ValueError("Los casos requieren PostgreSQL. Importá la base local antes de operar.")
    operation = request.match_info.get("operation", "list")
    if request.method == "GET":
        return web.json_response({"cases": await store.cases()})
    data = await request.json()
    if operation == "save":
        identifier = await change_case(service, data)
        state.config = await store.configuration()
        return web.json_response({"case_id": identifier, "cases": await store.cases()})
    case_id = data.get("case_id")
    if case_id not in {c["id"] for c in await store.cases()}:
        raise ValueError("El caso no pertenece a este espacio.")
    if operation == "history":
        return web.json_response(await store.case_history(case_id))
    if operation == "reevaluate":
        since, until = ai.bounds(
            data["start"], data["end"], data.get("timezone", "America/Montevideo")
        )
        async with state.report_guard:
            count = await store.reevaluate(
                case_id, data["revision"], since.isoformat(), until.isoformat()
            )
        return web.json_response({"evaluated": count})
    if operation == "delete":
        async with service.guard:
            running = bool(service.worker)
            await service._stop()
            try:
                await store.delete_case(case_id, data.get("confirmation"))
                state.config = await store.configuration()
            finally:
                if running:
                    await service._start()
        return web.json_response({"cases": await store.cases()})
    raise ValueError("Operación de caso desconocida.")


async def analysis_endpoint(request):
    state = request["workspace"]
    store = state.service.store
    if not getattr(store, "external", False):
        raise ValueError("El análisis trazable requiere PostgreSQL.")
    operation = request.match_info["operation"]
    data = await request.json()
    if operation == "connections":
        connections = json.loads(await store.desktop_setting("ai_connections") or "[]")
        return web.json_response({"connections": connections})
    if operation == "run-status":
        identifier = data.get("run_id", "")
        if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise ValueError("Identificador de envío inválido.")
        encoded = await store.desktop_setting("ai_run:" + identifier)
        if not encoded:
            return web.json_response({"status": "waiting", "events": []})
        record = json.loads(encoded)
        if record["case_id"] not in {c["id"] for c in await store.cases()}:
            raise ValueError("El caso ya no está disponible.")
        return web.json_response(record)
    if operation in {"test", "config"}:
        config = ai.AIConfig.model_validate(data)
        if operation == "test":
            await ai.generate(config, {"evidence": []})
            await store.set_desktop_setting(
                "ai_test:" + ai.connection_identity(config), utcnow().isoformat()
            )
        else:
            await require_test(store, config)
            await store.set_desktop_setting("ai_config", config.model_dump_json())
            connections = json.loads(await store.desktop_setting("ai_connections") or "[]")
            identity = ai.connection_identity(config)
            connections = [c for c in connections if c["id"] != identity]
            connections.insert(0, {"id": identity, "config": config.model_dump()})
            await store.set_desktop_setting("ai_connections", json.dumps(connections[:10]))
        return web.json_response(
            {
                "detail": "Conexión de IA verificada."
                if operation == "test"
                else "Configuración guardada."
            }
        )
    if operation == "bundle-general":
        snapshot = utcnow()
        async with state.report_guard, store.consistent_read():
            bundles = [
                await ai.build_bundle(
                    store,
                    case["id"],
                    data["start"],
                    data["end"],
                    data.get("timezone", "America/Montevideo"),
                    snapshot,
                )
                for case in await store.cases()
            ]
        packages = []
        for bundle in bundles:
            identifier = await ai.save_draft(
                store, bundle, {"facts": [], "inferences": [], "limitations": []}
            )
            packages.append({"id": identifier, "bundle": bundle, "instructions": ai.INSTRUCTIONS})
        return web.json_response({"packages": packages})
    if operation == "bundle":
        async with state.report_guard, store.consistent_read():
            bundle = await ai.build_bundle(
                store,
                data["case_id"],
                data["start"],
                data["end"],
                data.get("timezone", "America/Montevideo"),
            )
        identifier = await ai.save_draft(
            store, bundle, {"facts": [], "inferences": [], "limitations": []}
        )
        return web.json_response(
            {"id": identifier, "bundle": bundle, "instructions": ai.INSTRUCTIONS}
        )
    if operation == "list":
        async with store.reader() as conn:
            rows = [
                dict(r)
                for r in (
                    await conn.execute(
                        select(db.analysis_drafts)
                        .where(db.analysis_drafts.c.case_id == data["case_id"])
                        .order_by(db.analysis_drafts.c.created.desc())
                        .limit(30)
                    )
                ).mappings()
            ]
        return web.json_response({"drafts": rows})
    async with store.reader() as conn:
        row = (
            (
                await conn.execute(
                    select(db.analysis_drafts).where(db.analysis_drafts.c.id == data.get("id"))
                )
            )
            .mappings()
            .first()
        )
    if not row or row.status != "draft":
        raise ValueError("Seleccioná un borrador pendiente de revisión.")
    if operation == "generate":
        if data.get("confirm_send") is not True:
            raise ValueError("Revisá el paquete y confirmá su envío al proveedor.")
        encoded = await store.desktop_setting("ai_config")
        if not encoded:
            raise ValueError("Configurá y probá primero el proveedor de IA.")
        config = ai.AIConfig.model_validate_json(encoded)
        await require_test(store, config)
        run_id = data.get("run_id") or uuid4().hex
        if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise ValueError("Identificador de envío inválido.")
        if await store.desktop_setting("ai_run:" + run_id):
            raise ValueError("Este envío ya fue iniciado. Consultá su estado antes de repetirlo.")
        alternatives = data.get("alternatives", [])
        if not isinstance(alternatives, list) or len(alternatives) > 3:
            raise ValueError("Seleccioná hasta tres alternativas.")
        connections = json.loads(await store.desktop_setting("ai_connections") or "[]")
        known = {c["id"]: c["config"] for c in connections}
        configs, seen = [config], {ai.connection_identity(config)}
        for identity in alternatives:
            if not isinstance(identity, str) or identity not in known:
                raise ValueError("Alternativa desconocida; probá y guardá su conexión.")
            if identity not in seen:
                candidate = ai.AIConfig.model_validate(known[identity])
                await require_test(store, candidate)
                configs.append(candidate)
                seen.add(identity)
        async with state.report_guard:
            if await store.desktop_setting("ai_run:" + run_id):
                raise ValueError("Este envío ya fue iniciado; consultá su estado.")
            record = await ai_runs.execute(store, run_id, row.id, row.bundle, configs, require_test)
        return web.json_response({"id": record["draft_id"], "run": record})
    if operation == "manual":
        response = ai.validate_synthesis(data["response"], row.bundle)
        identifier = await ai.save_draft(
            store, row.bundle, response, "manual", str(data.get("model", "manual"))[:150]
        )
        return web.json_response({"id": identifier, "response": response})
    if operation == "review":
        if not isinstance(data.get("approve"), bool):
            raise ValueError("Indicá si aprobás o rechazás el borrador.")
        await ai.review_draft(store, row.id, data["response"], data["approve"])
        return web.json_response(
            {"detail": "Análisis aprobado." if data["approve"] else "Borrador rechazado."}
        )
    raise ValueError("Operación de análisis desconocida.")


async def require_test(store, config):
    value = await store.desktop_setting("ai_test:" + ai.connection_identity(config))
    if not value or utcnow() - __import__("datetime").datetime.fromisoformat(value) > timedelta(
        days=7
    ):
        raise ValueError("Probá esta conexión y modelo antes de utilizarlos.")
