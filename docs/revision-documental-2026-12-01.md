# Revisión documental · 1 de diciembre de 2026

Versión de referencia: **0.20.1**, según `pyproject.toml` y `uv.lock`. Alcance: README, CHANGELOG, guías Markdown del directorio docs y LEEME portable del repositorio. Se conservaron 14 antecedentes en `docs/historico/`; los JSON de auditorías previas y artefactos de distribución mantienen su condición histórica.

## Correcciones efectuadas

- PostgreSQL sustituye SQLite como base operativa; SQLite queda como origen de importación y compatibilidad explícita.
- Las cuentas del servidor usan esquemas PostgreSQL, no archivos operativos por usuario.
- El descarte preserva evidencia y la retención de casos requiere eliminación explícita; se retiraron instrucciones de purga/compactación SQLite como operación PostgreSQL.
- Listas y revisiones pertenecen al caso; claves pertenecen al usuario. El contexto se muestra en el desplegable Casos.
- Reportes, IA, aprobación y opciones sugeridas se describen sin prometer acceso gratuito, activación automática ni integraciones ausentes.
- Se actualizaron versión, rutas de paquetes y comandos multiplataforma; se distinguieron instalaciones desde fuente y portables.
- Se separaron pruebas históricas, verificaciones de paquetes y tareas pendientes. Se registró el benchmark que incumple el objetivo de visualización.

## Base de contraste

Se revisaron `settings.py`, `storage/postgres.py`, `relational_schema.py`, migraciones p001–p003, `presentation/database_cli.py`, cuentas y endpoints de casos; bóveda y cifrado local; HTML, CSS y JavaScript; scripts de compilación, entradas, verificadores e instaladores y plantilla de servicio. Los rangos de tecnología corresponden a `pyproject.toml`; versiones resueltas, a `uv.lock`. Se comprobó la resolución de enlaces locales Markdown, la coherencia de versión y la existencia de archivos referenciados.

## Qué acredita esta revisión

Acredita coherencia documental con el código inspeccionado y las evidencias disponibles al cierre de esta revisión. No es certificación de seguridad, disponibilidad externa, rendimiento ni validación funcional integral. No se repitieron pruebas de producto durante una modificación exclusivamente documental. El [informe de validación](informe-validacion.md) registra pendientes concretos, sin convertirlos en aprobados.

Las copias incluidas en paquetes anteriores no se actualizaron retroactivamente. Los enlaces externos se conservan como referencias, no como servicios cuya disponibilidad o condiciones se hayan revalidado en esta revisión. Los documentos históricos muestran su fecha/versión original y no prevalecen sobre las guías vigentes.
