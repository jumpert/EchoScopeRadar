"""Explicit schema migrations, read-only imports and PostgreSQL backups."""

import asyncio
import json
import os
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import typer
from sqlalchemy import insert, select
from sqlalchemy.engine import make_url

from echoscope.settings import runtime_settings
from echoscope.storage import relational_schema as db
from echoscope.storage.import_sqlite import import_sqlite
from echoscope.storage.postgres import Store, workspace_schema

app = typer.Typer(
    no_args_is_help=True, help="Migraciones PostgreSQL e importación segura de SQLite."
)


def store_for(ctx, schema):
    target = ctx.obj or runtime_settings().database_target("radar.sqlite")
    if not str(target).startswith("postgresql"):
        raise ValueError("Este comando requiere una URL PostgreSQL como destino.")
    return Store(target, schema=schema or runtime_settings().database_schema)


@app.command("init")
def initialize(ctx: typer.Context, schema: str | None = None, username: str | None = None):
    """Create/migrate the workspace using the migration role; never starts monitoring."""

    async def operation():
        store = store_for(ctx, workspace_schema(username) if username else schema)
        await store.migrate(create_schema=True)
        if not username:
            auth = Store(store.url, schema="radar_auth")
            await auth.migrate(create_schema=True)
            await auth.engine.dispose()
        await store.engine.dispose()

    asyncio.run(operation())
    typer.echo("Migraciones PostgreSQL aplicadas.")


@app.command("import-sqlite")
def import_legacy(ctx: typer.Context, source: Path, schema: str | None = None):
    """Import an existing SQLite snapshot; the source is opened read-only."""

    async def operation():
        store = store_for(ctx, schema)
        async with store.opened(write=True):
            return await import_sqlite(store, source)

    result = asyncio.run(operation())
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command("import-accounts")
def import_accounts(ctx: typer.Context, source: Path):
    """Import account password verifiers without changing their passwords."""
    path = source.resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        accounts = conn.execute("SELECT name,salt,digest FROM account").fetchall()

    async def operation():
        store = store_for(ctx, "radar_auth")
        async with store.opened(write=True), store.transaction() as conn:
            if await conn.scalar(select(db.account.c.name).limit(1)):
                raise ValueError("La importación de cuentas requiere un destino vacío.")
            for name, salt, digest in accounts:
                await conn.execute(insert(db.account).values(name=name, salt=salt, digest=digest))

    asyncio.run(operation())
    typer.echo(
        f"Cuentas importadas: {len(accounts)}. Importá sus bases en esquemas de usuario antes de iniciar el servidor."
    )


def pg_tool(name, url, arguments, bin_dir):
    target = make_url(str(url))
    executable = (
        str(bin_dir / (name + (".exe" if os.name == "nt" else "")))
        if bin_dir
        else shutil.which(name)
    )
    if not executable:
        raise ValueError(f"No se encontró {name}; indicá --bin-dir con los binarios PostgreSQL.")
    environment = dict(os.environ)
    if target.password:
        environment["PGPASSWORD"] = target.password
    # Secrets are never command-line arguments or logged.
    args = [
        executable,
        "--host",
        target.host or "localhost",
        "--port",
        str(target.port or 5432),
        "--username",
        target.username or "postgres",
        "--dbname",
        target.database,
        *arguments,
    ]
    result = subprocess.run(args, env=environment, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(
            f"{name} falló; verificá conexión, permisos y versión de las herramientas."
        )


@app.command("backup")
def backup(ctx: typer.Context, output: Path, bin_dir: Path | None = None):
    """Back up the whole database, including accounts and all case schemas."""
    if output.exists():
        raise ValueError("Elegí un archivo nuevo para no sobrescribir un respaldo.")
    target = ctx.obj or runtime_settings().database_target("radar.sqlite")
    pg_tool(
        "pg_dump",
        target,
        ["--format=custom", "--no-owner", "--file", str(output.resolve())],
        bin_dir,
    )
    typer.echo("Respaldo PostgreSQL creado.")


@app.command("restore")
def restore(ctx: typer.Context, source: Path, bin_dir: Path | None = None):
    """Restore into an EMPTY database selected explicitly by --database-url."""
    if not ctx.obj:
        raise ValueError("Indicá explícitamente --database-url con una base vacía de restauración.")
    import psycopg

    url = make_url(str(ctx.obj)).set(drivername="postgresql")
    with psycopg.connect(url.render_as_string(hide_password=False)) as conn:
        count = conn.execute(
            "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema')"
        ).fetchone()[0]
        if count:
            raise ValueError("La restauración requiere una base destino vacía.")
    pg_tool(
        "pg_restore",
        ctx.obj,
        ["--single-transaction", "--no-owner", "--no-acl", str(source.resolve(strict=True))],
        bin_dir,
    )
    typer.echo("Respaldo restaurado. Verificá los conteos antes de cambiar la conexión operativa.")
