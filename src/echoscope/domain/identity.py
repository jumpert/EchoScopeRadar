import json
from hashlib import sha256


def alert_identity(job, origin, external_id, body):
    return sha256(
        json.dumps((job, origin, external_id, body), ensure_ascii=False).encode()
    ).hexdigest()


def alert_key(result):
    if result.evaluation_id is not None:
        return sha256(f"evaluation:{result.case_id}:{result.evaluation_id}".encode()).hexdigest()
    message = result.observation.message
    if result.case_id:
        return alert_identity(f"{result.case_id}:{result.job_id}", message.origin, message.external_id, message.text)
    return alert_identity(result.job_id, message.origin, message.external_id, message.text)


def record_identity(message):
    """Platform publication identity; identical text from different authors stays distinct."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    kind = str(message.kind)
    external = message.external_id
    origin = message.origin
    if kind in {"NEWS_ARTICLE", "FEED_ENTRY"} and message.url:
        parts = urlsplit(message.url)
        query = urlencode(
            sorted(
                (k, v)
                for k, v in parse_qsl(parts.query)
                if not k.startswith("utm_") and k not in {"fbclid", "gclid"}
            )
        )
        external = urlunsplit(
            ("https", parts.netloc.lower().removeprefix("www."), parts.path.rstrip("/"), query, "")
        )
        origin = "news"
    return sha256(json.dumps((origin, external), ensure_ascii=False).encode()).hexdigest()
