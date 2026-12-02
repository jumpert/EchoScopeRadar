# EchoScope Radar · 0.20.1

Mesa de monitoreo de noticias, comentarios, reseñas, foros y chats accesibles mediante conectores integrados. La interfaz principal funciona en el navegador; la captura continúa mientras el proceso y el equipo permanezcan activos.

## Instalación en Windows y Linux

La operación actual requiere **PostgreSQL externo**. Prepará base y roles antes de abrir el programa. Los paquetes incluyen Python y bibliotecas, pero no instalan PostgreSQL ni contienen credenciales reales.

| Entorno | Paquete en dist/0.20.1 | Abrir | Administración |
|---|---|---|---|
| Windows x86_64 | EchoScopeRadar-0.20.1-windows-x86_64.zip | Abrir EchoScope Radar.cmd | EchoScopeRadar-CLI.cmd |
| Linux x86_64, glibc ≥ 2.36 | EchoScopeRadar-0.20.1-linux-x86_64.tar.gz | ./abrir-echoscope.sh | ./echoscope-cli.sh |

Extraé la carpeta completa, conservando `_internal` y `tools` cuando exista. Copiá `.env.example` (Windows) o `instalacion.env.example` (Linux) a `.env`. Configurá la URL PostgreSQL y seguí [migración y permisos](docs/postgresql-casos-reportes.md).

Desde código fuente se requiere Python **3.12** y uv. Los comandos son comunes a ambos sistemas:

```sh
uv sync --locked --extra youtube
# Copiar .env.example a .env y configurar el rol de migración.
uv run --no-sync echoscope database init
uv run --no-sync echoscope database init --schema radar_practice
# Cambiar al rol de aplicación antes de operar.
uv run --no-sync echoscope-web --paused
```

Dirección local predeterminada: `http://127.0.0.1:8765/`. `--demo` selecciona la práctica separada y también requiere conexión configurada. `--env-file RUTA` selecciona otro archivo de entorno. SQLite queda para importación y compatibilidad explícita.

## Funciones actuales

- Hasta tres casos no archivados, incluidos los pausados, con listas y revisiones independientes. El desplegable **Casos** indica el contexto seleccionado.
- Consulta compartida de fuentes equivalentes dentro de un espacio de usuario, con evaluaciones y pausa independientes por caso.
- Versiones de contenido y decisiones trazables. Descartar conserva evidencia; reevaluar agrega resultados retrospectivos.
- Mesa, proyección, métricas, búsqueda y exportaciones con contexto de caso. Los subtotales de casos pueden superponerse.
- Reportes individuales y generales con evidencia y síntesis opcional de IA revisada y aprobada por el operador; intercambio manual JSON disponible.
- Credenciales compartidas entre casos del mismo usuario y aisladas entre cuentas. Guardar una clave no habilita un conector ausente.

Inteligencia y reportes incluye guía y ejemplo. Las sugerencias Gemini, Groq, OpenRouter y Ollama completan campos; no crean cuentas ni garantizan acceso gratuito. Se prueba la conexión antes de usarla.

## Documentación y pruebas

Consultá el [índice documental](docs/README.md), la [guía administrativa](docs/uso-administrativo.md), el [documento técnico](docs/documento-tecnico.md), [distribuciones](docs/inicio-automatico-y-distribuciones.md) y [servidor](docs/servidor.md). Versiones de dependencias: `uv.lock`. Cambios: [CHANGELOG](CHANGELOG.md).

```sh
uv run --no-sync ruff check src tests
uv run --no-sync pytest -q -m "not internet and not performance"
uv run --no-sync python scripts/validate-platform.py
```

Las integraciones PostgreSQL necesitan `ECHOSCOPE_TEST_PG_URL` con una base descartable. Red y carga requieren respectivamente `ECHOSCOPE_TEST_INTERNET=1` y `ECHOSCOPE_TEST_LOAD=1`. El [informe de validación](docs/informe-validacion.md) distingue evidencias de pendientes. No existe todavía certificación integral de navegador, proveedores reales ni capacidad web/PostgreSQL bajo carga.
