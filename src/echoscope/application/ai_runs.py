"""Durable, evidence-bound attempts with explicit quota-only failover."""

import asyncio
import json

from echoscope.application import intelligence as ai
from echoscope.domain.models import utcnow


async def execute(store, run_id, package_id, bundle, configs, check):
    record = {
        "id": run_id, "package_id": package_id, "case_id": bundle["case_id"],
        "bundle": bundle, "instructions": ai.INSTRUCTIONS, "prompt_version": ai.PROMPT_VERSION,
        "status": "preparing", "events": [], "draft_id": None,
    }

    async def event(status, config=None, detail=None):
        record["status"] = status
        record["events"].append({
            "at": utcnow().isoformat(), "status": status,
            "provider": config.provider if config else None,
            "model": config.model if config else None, "detail": detail,
        })
        await store.set_desktop_setting("ai_run:" + run_id, json.dumps(record))
        await store.set_desktop_setting("ai_last_run:" + bundle["case_id"], run_id)

    await event("preparing")
    try:
        for index, config in enumerate(configs):
            await check(store, config)
            await event("sending", config)
            try:
                response, usage = await ai.generate(config, bundle, include_usage=True)
            except ai.QuotaExceeded:
                await event("quota_exceeded", config, "Cuota o saldo insuficiente.")
                if index + 1 < len(configs):
                    await event("switching", configs[index + 1], "Se conserva el mismo paquete e instrucciones.")
                    continue
                await event("exhausted", config, "Contexto conservado. Configurá una alternativa y volvé a enviar.")
                return record
            record["usage"] = usage
            record["response"] = response
            record["provider"] = config.provider
            record["model"] = config.model
            await event("saving", config)
            record["draft_id"] = await ai.save_draft(store, bundle, response, config.provider, config.model)
            await event("succeeded", config, "Respuesta validada y borrador guardado; falta aprobación humana.")
            return record
    except asyncio.CancelledError:
        await event("interrupted", detail="Solicitud interrumpida; contexto conservado, sin reenvío automático.")
        raise
    except Exception:
        # Do not persist raw transport errors, URLs or credentials.
        await event("failed", detail="Falló la conexión, validación o persistencia. No se cambia de modelo por este error.")
        raise
    return record
