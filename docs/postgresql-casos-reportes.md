# PostgreSQL, casos y reportes · 0.20.1

## Instalación y migración

Para instalaciones portables, PostgreSQL debe prepararse por separado. Los scripts de aprovisionamiento descritos abajo pertenecen al repositorio y a la preparación local de Windows; no son un instalador genérico incluido en los ZIP/TAR.GZ. Desde fuente, los comandos `uv run --no-sync echoscope ...` funcionan en Windows y Linux. En paquetes, usá `EchoScopeRadar-CLI.cmd ...` o `./echoscope-cli.sh --env-file .env ...`.

PostgreSQL 18 funciona como proceso independiente de la aplicación. Cerrar EchoScope no detiene la base. Se incluye `scripts/start-postgres.py` para inicio por usuario al entrar a Windows; el inicio de EchoScope también comprueba e inicia la instancia preparada si hace falta. No se modifica PostgreSQL 17. El registro como servicio del sistema requiere una sesión de administrador; esta instalación funciona sin ese privilegio.

En esta instalación, `scripts/provision-postgres.py` prepara una instancia privada, roles de propietario, aplicación y consulta; importa una copia consistente de SQLite y verifica una restauración antes de cambiar `.env`. Los binarios proceden de EDB y deben verificarse contra su SHA256 publicado. Los datos se guardan fuera de OneDrive, en `%LOCALAPPDATA%/EchoScopeRadar/postgres18`; los binarios y comprobantes están en `.runtime/`, ignorado por Git.

```powershell
.venv/Scripts/python.exe scripts/provision-postgres.py --bin-dir RUTA/pgsql/bin --source RUTA/administracion.sqlite --activate
```

La base origen se abre en lectura y se bloquea su escritor durante la operación. No se ejecutan migraciones sobre ella. Se guardan una copia SQLite, un respaldo PostgreSQL y el resultado de su restauración. Si falla alguna comprobación, no se cambia la conexión. Una instalación parcial conserva sus credenciales de recuperación en `.runtime/postgres-secrets.json`; no se debe repetir sobre el mismo directorio de datos.

Para una instalación PostgreSQL existente, configurar la URL del **rol de migración** y ejecutar:

```powershell
.venv/Scripts/python.exe -m echoscope database init
.venv/Scripts/python.exe -m echoscope database init --schema radar_practice
.venv/Scripts/python.exe -m echoscope database import-sqlite RUTA/administracion.sqlite
```

Después configurar `ECHOSCOPE_DATABASE_URL` con el rol de aplicación. Este necesita `USAGE` del esquema, DML de tablas y uso de secuencias; no necesita crear ni alterar tablas. La cadena PostgreSQL es independiente: `p001` crea el modelo, `p002` incorpora alias de identidad y `p003` preserva capturas históricas que comparten versión y fuente. Las migraciones SQLite 001–005 se conservan. Nunca abrir el origen antiguo en escritura antes de importar: la 005 elimina duplicados.

El importador acepta esquemas 001–005, conserva coincidencias y verifica los hashes disponibles. Los datos cuya lista histórica no se puede reconstruir se marcan `imported_unknown`, con revisión desconocida. Las reglas originales sí se conservan. No se puede recuperar contenido que ya se hubiera eliminado sin disponer de un respaldo.

## Conectar DBeaver

Crear una conexión PostgreSQL. Los parámetros de esta instalación están en **`.runtime/DBManager.txt`**; contiene una contraseña local y no debe compartirse ni versionarse. El rol `radar_reader` tiene acceso a las vistas `radar_local.casos`, `capturas`, `detecciones` y `revisiones`, sin acceso a la bóveda ni a las cuentas.

```sql
SELECT * FROM radar_local.casos;
SELECT * FROM radar_local.detecciones ORDER BY evaluado_utc DESC LIMIT 100;
SELECT * FROM radar_local.revisiones ORDER BY creado_utc DESC;
```

## Casos y listas

```mermaid
erDiagram
    messages ||--o{ message_aliases : identifica
    messages ||--o{ message_versions : conserva
    message_versions ||--o{ message_sources : captura
    cases ||--|| white_lists : define
    white_lists ||--o{ list_revisions : versiona
    cases ||--o{ case_sources : sigue
    cases ||--o{ evaluations : evalua
    message_sources ||--o{ evaluations : sustenta
    list_revisions o|--o{ evaluations : aplica
    evaluations ||--o{ alerts : detecta
    rule_versions ||--o{ alerts : explica
    alerts ||--o{ match_occurrences : localiza
    cases ||--o{ analysis_drafts : analiza
```

Las fuentes operativas y sus parámetros se conservan en la configuración. `case_sources` guarda sus asociaciones y permite mantener referencias históricas a fuentes retiradas. Las decisiones actuales están en `alert_reviews`; `review_history` conserva la secuencia por identificador de evaluación. Los alias vinculan identificadores externos y URL con una identidad estable aunque cambie el enlace.

- **Administrar casos y listas** permite crear, renombrar, pausar, archivar y vincular fuentes. El asunto identifica la lista de cada caso.
- Máximo tres casos operativos, contando los pausados. Archivar libera un lugar y conserva el historial.
- Una fuente puede participar en los tres casos. Se comparte su consulta solamente dentro del mismo espacio y si coinciden tipo, parámetros, ventanas de seguimiento y credenciales.
- Cada revisión conserva definición y reglas. Volver a una lista anterior crea otra revisión.
- Los cambios rigen hacia adelante. **Reevaluar período con esta revisión** agrega evaluaciones retrospectivas de los textos disponibles del caso.
- Descartar es una decisión reversible. La consulta habitual oculta descartados; el historial y los informes conservan su evidencia. Las métricas históricas incluyen capturas y frases retiradas, también las descartadas.
- La retención automática no elimina evidencia de casos. El borrado explícito de un caso elimina sus asociaciones y versiones que ya no utiliza ningún otro caso.

Los totales generales deduplican por identidad de publicación. Los subtotales por caso se pueden superponer; no se suman para obtener el total general. Los chats que el conector mantiene únicamente en sesión no se convierten en evidencia persistida.

Si varias tareas equivalentes tienen intervalos distintos, la captura compartida utiliza el más frecuente configurado. El detalle de reglas y las decisiones siguen siendo independientes por caso.

## Reportes e inteligencia

La interfaz 0.20.1 incorpora guía con ejemplo, opciones sugeridas de conexión y un selector plegable de Casos que muestra el asunto. Las opciones no activan cuentas ni garantizan gratuidad. Groq y OpenRouter utilizan la clave de API compatible, que debe corresponder al servicio seleccionado.

**Inteligencia y reportes** permite preparar evidencia por período y zona horaria. La opción de todos los casos fija un corte común para elaborar un reporte general coherente. Los paquetes contienen hallazgos calculados localmente, evolución, fuentes, frases históricas, tipos, tono estimado y eventos técnicos.

La variación porcentual solo se presenta cuando se puede sostener una comparación de cobertura y configuración: antigüedad del caso, ausencia de cambios y registros de ejecución en ambos intervalos. Una importación histórica con cobertura desconocida muestra los conteos y explica por qué no calcula el porcentaje. Los períodos en curso comparan duraciones transcurridas equivalentes.

Las APIs admitidas son OpenAI Responses, Claude Messages, Gemini generateContent, servicios Chat Completions compatibles y Ollama Chat. Configurar proveedor, ID de modelo y, si corresponde, dirección del servicio. Las claves se seleccionan en **Claves API** y quedan cifradas; en Windows la clave maestra local se protege con DPAPI.

1. Probar y guardar la conexión: se envía una prueba sintética sin evidencia. La verificación dura siete días.
2. Preparar y revisar el paquete de un caso. El máximo de la selección para IA es 200 evaluaciones y 2.000 caracteres por texto; se informa lo omitido. YouTube se representa mediante referencia al original.
3. Enviar explícitamente a la IA, o exportar el paquete y sus instrucciones para trabajarlo manualmente.
4. Revisar/editar hechos, inferencias, limitaciones y referencias en los campos de la interfaz. El intercambio manual utiliza JSON. Solo se aceptan IDs presentes en el paquete de ese caso.
5. Aprobar o rechazar. Las aprobaciones registran operador, fecha, proveedor, modelo e instrucciones. El PDF solo incorpora síntesis aprobadas seleccionadas por el operador.

El reporte general contiene un panorama consolidado y una sección por caso. El individual contiene solo el caso elegido. Las síntesis aprobadas preservan su fecha de corte: para combinar varias en un informe general deben proceder de paquetes preparados con el mismo corte. El PDF explicita selección y límites; Base de datos ofrece exportaciones con mayor detalle.

No se utilizan aplicaciones de chat como si fueran APIs. Los planes gratuitos dependen del proveedor, sus cuotas y sus condiciones de uso de datos. Ollama permite procesar localmente si la computadora dispone de recursos suficientes. Por defecto no se cambia de proveedor. El operador puede autorizar hasta tres alternativas probadas; solo ante cuota o saldo insuficiente se reenvía el mismo paquete a las alternativas seleccionadas.

## Respaldos y recuperación

```powershell
.venv/Scripts/python.exe -m echoscope database backup RUTA/nuevo-respaldo.dump --bin-dir RUTA/pgsql/bin
# Usar una base vacía y una URL explícita para ensayar la restauración:
.venv/Scripts/python.exe -m echoscope --database-url URL_DESTINO database restore RUTA/nuevo-respaldo.dump --bin-dir RUTA/pgsql/bin
```

El respaldo abarca los esquemas de todos los casos y las cuentas. Guardar también la clave maestra de cifrado: las credenciales cifradas no se recuperan con el dump por sí solo. En Windows, el archivo DPAPI está ligado a la cuenta de Windows; para trasladar la instalación usar una clave maestra explícita conservada por el administrador.

Para una reversión antes de nuevas capturas, detener la estación PostgreSQL y abrir explícitamente la copia SQLite con la versión anterior. Las nuevas evidencias PostgreSQL no se convierten automáticamente al modelo antiguo de una sola lista; conservar su dump y exportaciones. La restauración de prueba no debe reemplazar la base operativa.

## Servidor con cuentas

Las cuentas se almacenan en `radar_auth.account`. Cada usuario utiliza un esquema `radar_` derivado del hash de su nombre. Antes de iniciar una cuenta nueva, el administrador ejecuta `database init --username NOMBRE`, aplica los permisos de aplicación e importa la base anterior en ese esquema con `database import-sqlite --schema ESQUEMA`.

`database import-accounts RUTA/accounts.sqlite` copia verificadores de contraseña en lectura y requiere un destino de cuentas vacío. La clave maestra del servidor debe conservarse para abrir las bóvedas importadas. El servidor sigue requiriendo HTTPS, autenticación y aislamiento de credenciales.

## Verificación

La suite normal usa SQLite explícito para regresión y prueba la lógica de proveedores sin llamadas reales. Para las pruebas de integración, configurar `ECHOSCOPE_TEST_PG_URL` con una base de prueba PostgreSQL. Cada prueba crea un esquema temporal propio y lo elimina al terminar. Las pruebas cubren importaciones 001–005, límite concurrente de casos, conservación de evidencia, reevaluación, endpoints, aprobaciones y generación de PDF.


El [informe de validación](informe-validacion.md) registra el alcance real. La existencia de pruebas automatizadas no significa que los proveedores externos ni el recorrido completo de navegador hayan sido validados.
