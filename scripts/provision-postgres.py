"""Provision a private PostgreSQL 18 instance and validate import/restore before cutover.

Run with the project's Python. Secrets are written only to ignored local files.
No existing PostgreSQL installation or SQLite source is replaced.
"""

import argparse
import asyncio
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
from contextlib import closing, nullcontext
from datetime import datetime
from pathlib import Path

import psycopg
from filelock import FileLock
from psycopg import sql
from sqlalchemy.engine import URL

from echoscope.storage.import_sqlite import import_sqlite
from echoscope.storage.postgres import Store

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".runtime"


def run(binary, *args, env=None):
    if Path(binary).stem == "pg_ctl" and "start" in args:
        data = args[args.index("-D") + 1]
        status = subprocess.run(
            [str(binary), "-D", str(data), "status"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if status.returncode == 0:
            return
    options = (
        {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if Path(binary).stem == "pg_ctl" and "start" in args
        else {"capture_output": True}
    )
    result = subprocess.run(
        [str(binary), *map(str, args)],
        env=env,
        **options,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if result.returncode:
        raise RuntimeError(f"Falló {Path(binary).name}. Revisá el registro de PostgreSQL.")


async def provision(args):
    LOCAL.mkdir(exist_ok=True)
    manifest_path = LOCAL / "postgres-install.json"
    if manifest_path.exists():
        raise ValueError(
            "La instalación ya está preparada; usá los comandos de respaldo/migración existentes."
        )
    binaries = args.bin_dir.resolve(strict=True)
    runtime = LOCAL / "pgsql18"
    if not runtime.exists():
        for folder in ("bin", "lib", "share"):
            shutil.copytree(binaries.parent / folder, runtime / folder)
    binaries = runtime / "bin"
    source = args.source.resolve(strict=True) if args.source else None
    data = args.data_dir.resolve()
    if data.exists() and not args.resume:
        raise ValueError("El directorio de datos ya existe; elegí uno nuevo.")
    owner_password, app_password, reader_password = (secrets.token_urlsafe(30) for _ in range(3))
    if args.resume:
        from sqlalchemy.engine import make_url

        saved = json.loads((LOCAL / "postgres-secrets.json").read_text(encoding="utf-8"))
        if Path(saved["data_dir"]).resolve() != data or saved["port"] != args.port:
            raise ValueError("El destino no coincide con la instalación parcial registrada.")
        owner_password = make_url(saved["owner_url"]).password
        app_password = make_url(saved["app_url"]).password
        reader_password = make_url(saved["reader_url"]).password
    else:
        password_file = LOCAL / "init-password.tmp"
        password_file.write_text(owner_password, encoding="utf-8")
        try:
            run(
                binaries / "initdb.exe",
                "-D",
                data,
                "-U",
                "radar_owner",
                "--auth=scram-sha-256",
                "--pwfile",
                password_file,
                "--encoding=UTF8",
                "--locale=C",
            )
        finally:
            password_file.unlink(missing_ok=True)

    def url(user, password, database="echoscope"):
        return URL.create(
            "postgresql",
            username=user,
            password=password,
            host="127.0.0.1",
            port=args.port,
            database=database,
        )

    owner = url("radar_owner", owner_password)
    environment = dict(os.environ, PGPASSWORD=owner_password)
    # Save recovery credentials immediately, even if a later import fails.
    recovery = {
        "owner_url": owner.render_as_string(hide_password=False),
        "app_url": url("radar_app", app_password).render_as_string(hide_password=False),
        "reader_url": url("radar_reader", reader_password).render_as_string(hide_password=False),
        "data_dir": str(data),
        "bin_dir": str(binaries),
        "port": args.port,
    }
    (LOCAL / "postgres-secrets.json").write_text(json.dumps(recovery, indent=2), encoding="utf-8")
    run(
        binaries / "pg_ctl.exe",
        "-D",
        data,
        "-l",
        LOCAL / "postgres.log",
        "-o",
        f"-p {args.port} -h 127.0.0.1",
        "-w",
        "start",
    )
    with psycopg.connect(
        url("radar_owner", owner_password, "postgres").render_as_string(hide_password=False),
        autocommit=True,
    ) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname='echoscope'").fetchone():
            conn.execute("CREATE DATABASE echoscope")
        for name, password in [("radar_app", app_password), ("radar_reader", reader_password)]:
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (name,)).fetchone():
                conn.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(name), sql.Literal(password)
                    )
                )
    store = Store(owner)
    await store.migrate(create_schema=True)
    auth = Store(owner, schema="radar_auth")
    await auth.migrate(create_schema=True)
    await auth.engine.dispose()
    practice = Store(owner, schema="radar_practice")
    await practice.migrate(create_schema=True)
    await practice.engine.dispose()
    report = {"postgres_version": run_version(binaries), "source": str(source) if source else None}
    if source:
        backup = LOCAL / "backups" / f"sqlite-origin-{datetime.now():%Y%m%d-%H%M%S}.sqlite"
        backup.parent.mkdir(exist_ok=True)
        with (
            closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original,
            closing(sqlite3.connect(backup)) as copy,
        ):
            original.backup(copy)
        async with store.opened(write=True):
            report["import"] = await import_sqlite(store, backup)
    with psycopg.connect(owner.render_as_string(hide_password=False)) as conn:
        for schema in ("radar_local", "radar_auth", "radar_practice"):
            conn.execute(
                sql.SQL("GRANT USAGE ON SCHEMA {} TO radar_app").format(sql.Identifier(schema))
            )
            conn.execute(
                sql.SQL(
                    "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA {} TO radar_app"
                ).format(sql.Identifier(schema))
            )
            conn.execute(
                sql.SQL("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA {} TO radar_app").format(
                    sql.Identifier(schema)
                )
            )
        conn.execute("GRANT USAGE ON SCHEMA radar_local TO radar_reader")
        for view in ("casos", "capturas", "detecciones", "revisiones"):
            conn.execute(
                sql.SQL("GRANT SELECT ON radar_local.{} TO radar_reader").format(
                    sql.Identifier(view)
                )
            )
    backup_pg = LOCAL / "backups" / "postgres-before-cutover.dump"
    backup_pg.parent.mkdir(exist_ok=True)
    options = ["--host", "127.0.0.1", "--port", str(args.port), "--username", "radar_owner"]
    run(
        binaries / "pg_dump.exe",
        *options,
        "--dbname",
        "echoscope",
        "--format=custom",
        "--file",
        backup_pg,
        env=environment,
    )
    restore_name = "echoscope_restore_" + secrets.token_hex(5)
    with psycopg.connect(
        url("radar_owner", owner_password, "postgres").render_as_string(hide_password=False),
        autocommit=True,
    ) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restore_name)))
    run(
        binaries / "pg_restore.exe",
        *options,
        "--dbname",
        restore_name,
        "--single-transaction",
        "--no-owner",
        "--no-acl",
        backup_pg,
        env=environment,
    )
    counts = {}
    for database in ("echoscope", restore_name):
        with psycopg.connect(
            url("radar_owner", owner_password, database).render_as_string(hide_password=False)
        ) as conn:
            counts[database] = {
                table: conn.execute(
                    sql.SQL("SELECT count(*) FROM radar_local.{}").format(sql.Identifier(table))
                ).fetchone()[0]
                for table in (
                    "messages",
                    "message_versions",
                    "message_sources",
                    "evaluations",
                    "alerts",
                    "match_occurrences",
                    "cases",
                    "list_revisions",
                )
            }
    if counts["echoscope"] != counts[restore_name]:
        raise ValueError("Los conteos de la restauración no coinciden; no se activó el destino.")
    report["restore_verified"] = True
    report["counts"] = counts["echoscope"]
    report["restore_database"] = restore_name
    # Validate that the application role can open the imported workspace.
    application = Store(recovery["app_url"])
    async with application.opened(write=True):
        report["application_role_verified"] = True
        report["cases"] = len(await application.cases())
    with psycopg.connect(recovery["reader_url"]) as conn:
        conn.execute("SELECT * FROM radar_local.casos LIMIT 1")
        report["reader_role_verified"] = True
    report["activated"] = False
    if args.activate:
        env_path = ROOT / ".env"
        current = env_path.read_text(encoding="utf-8-sig") if env_path.exists() else ""
        if current:
            (LOCAL / "environment-before-cutover.env").write_text(current, encoding="utf-8")
        lines = [
            line
            for line in current.splitlines()
            if not line.startswith(("ECHOSCOPE_DATABASE_URL=", "ECHOSCOPE_DATABASE_SCHEMA="))
        ]
        lines.extend(
            [
                "ECHOSCOPE_DATABASE_URL=" + recovery["app_url"],
                "ECHOSCOPE_DATABASE_SCHEMA=radar_local",
            ]
        )
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        report["activated"] = True
    manifest_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (LOCAL / "DBManager.txt").write_text(
        "PostgreSQL / DBeaver\nHost: 127.0.0.1\nPort: "
        + str(args.port)
        + "\nDatabase: echoscope\nUser: radar_reader\nPassword: "
        + reader_password
        + "\nSchema: radar_local\nViews: casos, capturas, detecciones, revisiones\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


def run_version(binaries):
    return subprocess.check_output([str(binaries / "postgres.exe"), "--version"], text=True).strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("LOCALAPPDATA", str(LOCAL))) / "EchoScopeRadar" / "postgres18",
    )
    parser.add_argument("--port", type=int, default=55434)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--activate", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    with (
        FileLock(str(args.source.resolve()) + ".writer.lock", timeout=0)
        if args.source
        else nullcontext()
    ):
        asyncio.run(provision(args))
