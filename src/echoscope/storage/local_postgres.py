"""Start the provisioned independent local PostgreSQL process after a PC restart."""

import json
import os
import subprocess
from pathlib import Path

from sqlalchemy.engine import make_url


def ensure_running(url):
    manifest = Path(
        os.environ.get(
            "ECHOSCOPE_PG_INSTALL",
            Path(__file__).resolve().parents[3] / ".runtime/postgres-secrets.json",
        )
    )
    if not manifest.is_file():
        return
    installed = json.loads(manifest.read_text(encoding="utf-8"))
    expected = make_url(installed["app_url"])
    if (url.host, url.port, url.database) != (expected.host, expected.port, expected.database):
        return
    executable = Path(installed["bin_dir"]) / ("pg_ctl.exe" if os.name == "nt" else "pg_ctl")
    options = {
        "capture_output": True,
        "text": True,
        "creationflags": subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    }
    status = subprocess.run([str(executable), "-D", installed["data_dir"], "status"], **options)
    if status.returncode == 0:
        return
    start_options=dict(options)
    start_options.pop("capture_output")
    start_options.update(stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    result = subprocess.run(
        [
            str(executable),
            "-D",
            installed["data_dir"],
            "-l",
            str(manifest.parent / "postgres.log"),
            "-o",
            f"-p {installed['port']} -h 127.0.0.1",
            "-w",
            "start",
        ],
        **start_options,
    )
    if result.returncode:
        raise ValueError("No se pudo iniciar PostgreSQL local. Revisá .runtime/postgres.log.")
