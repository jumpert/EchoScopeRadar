"""Exercise an extracted release with an explicitly disposable PostgreSQL database."""

import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path


def main():
    archive = Path(sys.argv[1]).resolve(strict=True)
    windows = archive.suffix == ".zip"
    with tempfile.TemporaryDirectory(prefix="echoscope-release-") as temporary:
        root = Path(temporary)
        if windows:
            with zipfile.ZipFile(archive) as bundle:
                bundle.extractall(root)
            package = root / "EchoScopeRadar"
            binary = package / "EchoScopeRadar.exe"
            cli = [str(package / "tools/EchoScopeRadar-cli/EchoScopeRadar-cli.exe")]
        else:
            with tarfile.open(archive) as bundle:
                bundle.extractall(root, filter="data")
            package = root / "EchoScopeRadar-linux-x86_64"
            binary = package / "EchoScopeRadar"
            cli = [str(binary), "--cli"]
            for script in ("abrir-echoscope.sh", "echoscope-cli.sh", "install-linux-service.sh"):
                subprocess.run(["sh", "-n", str(package / script)], check=True)
        env_file = root / "blank.env"
        env_file.touch()
        environment = {key: value for key, value in os.environ.items()
                       if not key.startswith("ECHOSCOPE_")}
        environment.update(ECHOSCOPE_DATA_DIR=str(root / "data"),
                           ECHOSCOPE_ENV_FILE=str(env_file),
                           ECHOSCOPE_DATABASE_URL=os.environ["BUNDLE_DATABASE_URL"])
        startup = {}
        if windows:
            info = subprocess.STARTUPINFO()
            info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            info.wShowWindow = subprocess.SW_HIDE
            startup["startupinfo"] = info

        def run(arguments):
            return subprocess.run(arguments, env=environment, cwd=root, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=60,
                                  **startup)

        for arguments in ([*cli, "--help"], [*cli, "database", "init"],
                          [*cli, "database", "init", "--schema", "radar_practice"]):
            result = run(arguments)
            assert result.returncode == 0, result.stdout + result.stderr
        # The refusal to overwrite a populated DB verifies the synchronous psycopg
        # driver too, without restoring anything or requiring external pg_restore.
        result = run([*cli, "--database-url", environment["ECHOSCOPE_DATABASE_URL"],
                      "database", "restore", str(root / "unused.dump")])
        assert result.returncode != 0 and "destino vac" in result.stdout + result.stderr, (
            result.stdout + result.stderr
        )
        log = root / "application.log"
        with log.open("wb") as output:
            worker = subprocess.Popen([str(binary), "--demo", "--no-browser", "--port", "18765"],
                                      cwd=root, env=environment, stdout=output,
                                      stderr=subprocess.STDOUT, **startup)
            try:
                endpoint = "http://127.0.0.1:18765"
                deadline = time.monotonic() + 40
                while True:
                    try:
                        with urllib.request.urlopen(endpoint + "/api/bootstrap", timeout=2) as response:
                            bootstrap = json.load(response)
                        break
                    except (urllib.error.URLError, TimeoutError):
                        if worker.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError(log.read_text(errors="replace"))
                        time.sleep(.2)
                assert bootstrap["version"] == "0.20.2" and bootstrap["practice"]

                def post(path):
                    request = urllib.request.Request(endpoint + path, data=b"{}", headers={
                        "Origin": endpoint, "Content-Type": "application/json",
                        "X-EchoScope-Token": bootstrap["token"],
                    })
                    with urllib.request.urlopen(request, timeout=10) as response:
                        return response.read()

                time.sleep(3)
                stats = json.loads(post("/api/data-storage"))
                assert stats["counts"]["message_sources"] > 0, stats
                post("/api/shutdown")
                worker.wait(timeout=15)
                assert worker.returncode == 0, log.read_text(errors="replace")
                print(json.dumps({"artifact": archive.name, "version": bootstrap["version"],
                                  "postgresql_migrations": "ok", "asyncpg": "ok",
                                  "psycopg": "ok", "captures": stats["counts"]["message_sources"],
                                  "shutdown_exit": worker.returncode}))
            finally:
                if worker.poll() is None:
                    worker.terminate()
                    worker.wait(timeout=15)


if __name__ == "__main__":
    main()

