"""Capture sharing never crosses provider settings, credentials or workspace boundaries."""

import json
from hashlib import sha256


def capture_identity(source):
    values = {
        name: getattr(source, name)
        for name in (
            "type",
            "params",
            "tracking",
            "initial_days",
            "follow_days",
            "resources_per_cycle",
        )
    }
    for name in ("credential", "comment_credential"):
        credential = getattr(source, name)
        values[name] = (
            (credential.kind, credential.resolve() or credential.env) if credential else None
        )
    return sha256(json.dumps(values, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
