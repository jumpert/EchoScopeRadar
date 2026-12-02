"""Cached, account-scoped agenda of public YouTube broadcasts."""

import asyncio
import json
from datetime import datetime, timedelta

import aiohttp

from echoscope.application.config import Credential
from echoscope.application.ports import ConnectorError
from echoscope.connectors.youtube import youtube_headers
from echoscope.connectors.youtube_comments import VIDEO_ID, _get
from echoscope.domain.models import utcnow
from echoscope.domain.rules import evaluate


async def collect_upcoming(config, previous=()):
    rules = tuple(rule.compile() for group in config.rule_sets.values() for rule in group)
    terms = list(
        dict.fromkeys(rule.phrase for group in config.rule_sets.values() for rule in group)
    )
    if terms:
        offset = (int(utcnow().timestamp()) // 1800 * 12) % len(terms)
        terms = terms[offset:] + terms[:offset]
    selected = []
    for term in terms:
        if len("|".join(selected + [term])) > 450 or len(selected) == 12:
            break
        selected.append(term.replace("|", " "))
    channels = list(
        dict.fromkeys(
            source.params.get("channel")
            for source in config.sources
            if source.type in {"youtube_channel", "youtube_channel_live"}
            and source.params.get("channel")
            and any(job.enabled and job.source == source.id for job in config.jobs)
        )
    )
    cycle = int(utcnow().timestamp()) // 1800
    channel = channels[(cycle // 3) % len(channels)] if channels and cycle % 3 else None
    headers = youtube_headers(Credential(kind="api_key", env="ECHOSCOPE_YOUTUBE_KEY"))
    direct = {
        source.params["video_id"]
        for source in config.sources
        if source.type == "youtube_live"
        and VIDEO_ID.fullmatch(source.params.get("video_id", ""))
        and any(job.enabled and job.source == source.id for job in config.jobs)
    }
    async with aiohttp.ClientSession(
        trust_env=False, timeout=aiohttp.ClientTimeout(total=25)
    ) as session:
        ids = set(direct) | {
            item["id"] for item in previous[:50] if VIDEO_ID.fullmatch(item.get("id", ""))
        }
        if selected or channel:
            search_params = {
                "part": "snippet",
                "type": "video",
                "eventType": "upcoming",
                "maxResults": 25,
            }
            if channel:
                if channel.startswith("@"):
                    resolved = await _get(
                        session, "channels", {"part": "id", "forHandle": channel}, headers
                    )
                    channel_id = next((item["id"] for item in resolved.get("items", [])), "")
                    if not channel_id:
                        raise ValueError("Canal no disponible")
                else:
                    channel_id = channel
                search_params["channelId"] = channel_id
            else:
                search_params["q"] = "|".join(selected)
            data = await _get(
                session,
                "search",
                search_params,
                headers,
            )
            ids.update(item.get("id", {}).get("videoId", "") for item in data.get("items", []))
        ids = sorted(identifier for identifier in ids if VIDEO_ID.fullmatch(identifier))
        items = []
        for offset in range(0, len(ids), 50):
            data = await _get(
                session,
                "videos",
                {"part": "snippet,liveStreamingDetails", "id": ",".join(ids[offset : offset + 50])},
                headers,
            )
            for video in data.get("items", []):
                details, snippet = video.get("liveStreamingDetails", {}), video.get("snippet", {})
                scheduled = details.get("scheduledStartTime")
                identifier = video.get("id", "")
                text = "\n".join([snippet.get("title", ""), snippet.get("description", "")])
                matches = evaluate(text, rules)
                if (
                    not scheduled
                    or details.get("actualEndTime")
                    or (not matches and identifier not in direct)
                ):
                    continue
                try:
                    stamp = datetime.fromisoformat(scheduled.replace("Z", "+00:00"))
                    if stamp.tzinfo is None:
                        continue
                except ValueError:
                    continue
                items.append(
                    {
                        "id": identifier,
                        "title": snippet.get("title") or "Directo de YouTube",
                        "channel": snippet.get("channelTitle", "YouTube"),
                        "url": f"https://www.youtube.com/watch?v={identifier}",
                        "scheduled_at": stamp.isoformat(),
                        "published_at": snippet.get("publishedAt"),
                        "state": "live" if details.get("actualStartTime") else "scheduled",
                        "terms": list(
                            dict.fromkeys(
                                rule.phrase
                                for rule in rules
                                if any(match.rule_id == rule.id for match in matches)
                            )
                        ),
                        "explicit": identifier in direct,
                    }
                )
    items.sort(key=lambda item: item["scheduled_at"])
    note = (
        (f"Canal consultado: {channel}. " if channel else "Búsqueda por lista blanca. ")
        + "YouTube · Hasta 25 resultados públicos por búsqueda. No incluye emisiones privadas ni redes sin conector."
    )
    note += " Se alternan canales configurados y búsqueda por temas entre ciclos, conservando la agenda previa. Activa el seguimiento para continuar consultando. "
    if len(selected) < len(terms):
        note += f" Esta consulta usa {len(selected)} de {len(terms)} términos en rotación; los restantes se consultan en ciclos siguientes."
    return items, note


class UpcomingAgenda:
    def __init__(self, workspace):
        self.workspace = workspace
        self.cache = {"items": [], "checked_at": None, "detail": "Pendiente de consulta."}
        self.lock = asyncio.Lock()
        self.task = None
        self.next_at = None

    async def start(self):
        stored = await self.workspace.service.store.desktop_setting("upcoming_agenda")
        if stored:
            try:
                self.cache = json.loads(stored)
                self.next_at = datetime.fromisoformat(self.cache["checked_at"]) + timedelta(
                    minutes=30
                )
            except (ValueError, KeyError, TypeError):
                pass
        if not self.workspace.practice:
            self.task = asyncio.create_task(self.run())

    async def run(self):
        while True:
            if self.workspace.service.worker:
                try:
                    await self.refresh()
                except Exception as error:
                    import logging

                    logging.getLogger(__name__).warning(
                        "agenda_refresh_failed type=%s", type(error).__name__
                    )
                    self.cache["detail"] = (
                        "La agenda no pudo actualizarse; se reintentará en el siguiente ciclo."
                    )
            await asyncio.sleep(60)

    async def refresh(self):
        async with self.lock:
            if self.next_at and utcnow() < self.next_at:
                return
            self.next_at = utcnow() + timedelta(minutes=30)
            if self.workspace.practice:
                self.cache["detail"] = "Modo de práctica: no se consulta YouTube."
                return
            try:
                async with asyncio.timeout(30):
                    items, detail = await collect_upcoming(
                        self.workspace.config, self.cache["items"]
                    )
                self.cache = {"items": items, "detail": detail, "checked_at": utcnow().isoformat()}
                await self.workspace.service.store.set_desktop_setting(
                    "upcoming_agenda", json.dumps(self.cache)
                )
            except ConnectorError as error:
                self.cache["detail"] = f"Agenda sin actualizar: {error.label}. Revisá Claves API."
            except (TimeoutError, aiohttp.ClientError, ValueError):
                self.cache["detail"] = (
                    "No se pudo actualizar la agenda. Se conserva la última consulta."
                )

    async def close(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None

    def public(self):
        rules = tuple(
            rule.compile() for group in self.workspace.config.rule_sets.values() for rule in group
        )
        direct = {
            source.params.get("video_id")
            for source in self.workspace.config.sources
            if source.type == "youtube_live"
            and any(job.enabled and job.source == source.id for job in self.workspace.config.jobs)
        }
        items = [
            item
            for item in self.cache["items"]
            if item["id"] in direct
            or evaluate(item["title"], rules)
            or any(
                term.casefold()
                in {
                    rule.phrase.casefold()
                    for group in self.workspace.config.rule_sets.values()
                    for rule in group
                }
                for term in item.get("terms", [])
            )
        ]
        return {
            **self.cache,
            "items": items,
            "next_at": self.next_at.isoformat() if self.next_at else None,
        }
