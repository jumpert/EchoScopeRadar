"""Hidden, per-user PostgreSQL startup; does not open or start EchoScope monitoring."""

import json
import os
from pathlib import Path

from sqlalchemy.engine import make_url

from echoscope.storage.local_postgres import ensure_running

root = Path(__file__).resolve().parents[1]
manifest = root / ".runtime/postgres-secrets.json"
if __name__ == "__main__":
    try:
        installed = json.loads(manifest.read_text(encoding="utf-8"))
        os.environ["ECHOSCOPE_PG_INSTALL"] = str(manifest)
        ensure_running(make_url(installed["app_url"]))
    except Exception as error:
        (root / ".runtime/postgres-startup-error.log").write_text(
            type(error).__name__ + ": no se pudo iniciar PostgreSQL; revisar postgres.log",
            encoding="utf-8",
        )
        raise
