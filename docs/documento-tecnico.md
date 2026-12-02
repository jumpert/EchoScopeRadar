# Documento técnico · 0.20.1

## Tecnologías y versiones

La versión del producto se declara en `pyproject.toml` y debe coincidir con `uv.lock`. Python soportado: >=3.12,<3.13. `uv.lock` contiene las versiones resueltas; los rangos de `pyproject.toml` no son una lista de versiones instaladas.

| Área | Implementación |
|---|---|
| Web | aiohttp, HTML, CSS y JavaScript; gráficos SVG locales |
| Modelos y configuración | dataclasses, Pydantic, PyYAML, python-dotenv, platformdirs |
| Persistencia operativa | SQLAlchemy asíncrono, asyncpg y PostgreSQL externo |
| Cuentas y restauración | psycopg con distribución binaria |
| Migraciones | Alembic; cadenas PostgreSQL y SQLite independientes |
| Compatibilidad e importación | aiosqlite, SQLite; importación del origen en lectura |
| Reglas | Normalización, regex, alias y estimación local de tono |
| Credenciales | Fernet; DPAPI Windows o archivo privado Unix, salvo clave explícita |
| Exportaciones | ReportLab PDF, openpyxl Excel, CSV estándar |
| Interfaces anteriores | Typer/Rich CLI, Textual TUI y escritorio anterior |
| Distribución y pruebas | PyInstaller, uv, pytest/pytest-asyncio, Ruff, Docker Linux |
| YouTube opcional | grpcio y protobuf, extra `youtube` |

## Arquitectura y archivos

```mermaid
flowchart TD
    UI[Interfaz web] --> HTTP[presentation/web.py y case_api.py]
    CLI[CLI y TUI] --> APP[application: administración y motor asyncio]
    HTTP --> APP
    APP --> DOMAIN[domain: identidad, reglas y mensajes]
    APP --> STORE[storage/factory.py y contratos]
    STORE --> PG[storage/postgres.py]
    STORE --> SQLITE[storage/sqlite.py: compatibilidad]
    PG --> DB[(PostgreSQL externo)]
    APP --> CONN[connectors: fuentes y transporte]
    HTTP --> AI[application/intelligence.py]
    AI --> PROVIDER[API IA o intercambio manual]
    HTTP --> PDF[presentation/intelligence_report.py]
```

El motor coordina tareas, checkpoints, reintentos y evaluación. Las fuentes equivalentes pueden compartir captura dentro del usuario, y cada caso mantiene sus evaluaciones. El almacén PostgreSQL conserva su propio aislamiento de esquema y arrendamiento de motor. No hay soporte implementado para cambiar a MySQL o SQL Server solo sustituyendo el driver.

## Modelo persistido

`relational_schema.py` declara el esquema externo. Mensajes e identificadores alternativos apuntan a versiones de texto; las observaciones conservan metadatos de captura. Casos se vinculan a fuentes y listas; las revisiones de lista y reglas explican las evaluaciones. Alertas y ocurrencias indican términos y posiciones. Las decisiones actuales y su secuencia histórica están separadas. Paquetes y borradores de inteligencia conservan corte, procedencia y aprobación.

El [MER y las reglas de conservación](postgresql-casos-reportes.md) describen relaciones. PostgreSQL usa JSONB mediante el tipo adaptado del modelo. Las vistas de consulta se crean en `p001`; `p002` agrega alias y `p003` preserva procedencias de captura. Las migraciones SQLite 001–005 no deben aplicarse al origen antes de importar. El límite de tres casos no archivados se respalda con slots y restricciones de base.

El espacio local usa `radar_local`, práctica `radar_practice`, cuentas `radar_auth.account` y usuarios `radar_` más SHA256(nombre) truncado a 32 caracteres. Las configuraciones operativas de fuentes y tareas siguen representadas en la configuración; no debe suponerse que cada entidad lógica tiene una tabla física independiente.

## Entorno y seguridad operativa

`settings.py` define parámetros y validación. Variables de proceso prevalecen sobre el archivo; `--env-file` o `ECHOSCOPE_ENV_FILE` selecciona archivo, después se busca `.env` junto al ejecutable (directorio de trabajo al ejecutar desde fuente) y, si no existe, `instalacion.env` en el directorio de datos. Los argumentos explícitos se aplican a los campos que exponen. [Plantilla](../.env.example).

Los roles de migración, aplicación y lectura tienen propósitos distintos. El modo servidor requiere HTTPS, origen exacto, cuentas y clave maestra estable. La bóveda es del usuario, no del caso. No publicar logs, claves ni dumps. Las comprobaciones actuales no constituyen auditoría completa de seguridad.

## Inteligencia y verificación

Adaptadores: OpenAI Responses, Anthropic Messages, Gemini generateContent, Chat Completions compatible y Ollama Chat. Los cálculos se realizan localmente; el modelo devuelve síntesis sujeta a validación de referencias y aprobación. El cambio por cuota requiere alternativas probadas y autorización explícita del operador. Las sugerencias de la interfaz no acreditan acceso ni una posición en un ranking global.

[Guía de operación](guia-tecnica-operacion.md), [validación y límites](informe-validacion.md), [benchmark](benchmark-2026-12-01.md) y [distribuciones](inicio-automatico-y-distribuciones.md).
