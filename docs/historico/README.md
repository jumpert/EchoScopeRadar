> ANTECEDENTE HISTÓRICO. Copia previa a la revisión documental del 01/12/2026. No usar como instrucciones de 0.20.1. Consultar el [índice vigente](../README.md).

# EchoScope Radar

## Versión 0.20.0 · PostgreSQL, casos y reportes trazables

La operación nueva utiliza **PostgreSQL externo**. Hasta tres casos funcionan simultáneamente, cada uno con asunto y lista blanca propios. Las fuentes se comparten sin duplicar la consulta cuando sus parámetros y credenciales coinciden. Las pestañas separan la visualización; pausar un caso no pausa los demás.

Las revisiones de listas, versiones de contenido y decisiones del operador se conservan. Descartar oculta un resultado; no elimina evidencia. Las reevaluaciones son explícitas y quedan identificadas como retrospectivas.

**Inteligencia y reportes** prepara informes por caso o generales, con métricas, hallazgos locales, evidencia y síntesis opcionales de OpenAI, Claude, Gemini, APIs compatibles u Ollama. Las síntesis requieren revisión y aprobación antes de exportarse. También se admite el intercambio manual de paquetes JSON.

La [guía de migración y operación PostgreSQL](../postgresql-casos-reportes.md) explica instalación, DBeaver, respaldos, restauración, cuentas e IA. Los apartados anteriores sobre SQLite se conservan como documentación histórica; las rutas SQLite requieren selección explícita y sirven para importación o reversión.

Centro de monitoreo para comentarios, reseñas, feeds y chats de directos. Cada panel muestra los mensajes recibidos, incluidas las capturas sin coincidencias. Las reglas resaltan términos en el texto original y agrupan sus apariciones por alerta.

![EchoScope Radar: radar que monitorea comentarios, noticias, reseñas y alertas](../assets/echoscope-radar-portada-v2.png)


## Inicio actual en Windows y Linux

Se requiere PostgreSQL 18 accesible y una base preparada. Para distribuciones portables, extraé el paquete completo y seguí `LEEME-PORTABLE.txt`; el programa incluye Python, no PostgreSQL. En Windows ejecutá `Abrir EchoScope Radar.cmd`; en Linux ejecutá `./abrir-echoscope.sh`. Para administrar la base usá `EchoScopeRadar-CLI.cmd` o `./echoscope-cli.sh`.

Desde el código fuente, instalá Python 3.12 y uv, ejecutá `uv sync --locked --extra youtube`, copiá `.env.example` a `.env` y configurá la URL PostgreSQL. Con el rol de migración ejecutá `uv run --no-sync echoscope database init` y `uv run --no-sync echoscope database init --schema radar_practice`. Después configurá el rol de aplicación y ejecutá `uv run --no-sync echoscope-web`. Las instrucciones completas de roles, importación y respaldo están en [PostgreSQL, casos y reportes](../postgresql-casos-reportes.md).

La [guía técnica y de uso](../guia-tecnica-operacion.md) describe arquitectura, funciones, casos de uso y verificación. Las secciones históricas siguientes documentan funciones anteriores: para instalación y persistencia prevalecen estas instrucciones actuales.

## Historial · versión 0.19.0 · Métricas configurables y mantenimiento de fuentes

La mesa muestra la fecha sobre la hora. **Desde / Hasta** permite consultar un día (un solo campo) o un rango; **Hoy** y **Todas las fechas** facilitan volver al seguimiento actual. El filtro usa la fecha de publicación o la de captura si falta, en hora local, y afecta paneles y alertas. **Ampliar alertas** agranda el panel; **Restaurar alertas** o Escape vuelve a la vista habitual.

[Inicio automático, distribuciones y dominio](../inicio-automatico-y-distribuciones.md). Los paquetes Windows ZIP y Linux TAR.GZ se generan en `dist/0.20.0/`; incluyen instaladores de inicio y usan configuración persistente `instalacion.env`.

[Auditoría de 16 medios, cobertura y registros](../prensa-y-segundo-plano.md). Se incorpora lectura pública de comentarios de Montevideo Portal, seguimiento de todas las noticias del recurso sin exigir coincidencia en el título, ejecución en segundo plano sin ventana adicional y persistencia de chats. Los comentarios que requieren claves o una integración pendiente se informan como tales.

En Windows, abrí **Abrir EchoScope Radar.cmd** para seguir prensa, YouTube, Bluesky y foros autorizados desde el navegador. Abrí **Probar EchoScope Radar.cmd** para practicar con datos simulados. En **Reseñas**, elegí **Cómo recibir reseñas** para empezar con el enlace de una página. **Descargar PDF** agrupa las alertas del período por publicación original y muestra su estado actual de revisión.

- [Guía para personal administrativo](../uso-administrativo.md)
- [Pruebas y notas de prensa de Uruguay](../fuentes-uruguay.md)
- [Historial de versiones](../../CHANGELOG.md)

En **Base de datos**, combiná filtros, abrí el contenido almacenado y exportá la consulta a Excel, CSV o PDF. La tabla de consulta es de solo lectura y respeta la cuenta del servidor. Almacenamiento y mantenimiento muestra la ruta real y permite previsualizar una limpieza por antigüedad. [Capacidad y acceso externo](../almacenamiento-y-acceso.md). [Guía de consulta y prensa](../consulta-visual-y-prensa.md).

Para generar la carpeta distribuible en Windows, ejecutá `powershell -NoProfile -File scripts/build-windows.ps1` desde el proyecto. El resultado queda en `dist/0.20.0/EchoScopeRadar/` y se abre con `EchoScopeRadar.exe`. Conservá la carpeta `_internal`.

- [Fuentes de Uruguay y requisitos de conexión](../fuentes-uruguay-conexiones.md)
- [Cómo consultar directamente la base](../consulta-base-datos.md)
- [Validación de comentarios y cuentas propias](../validacion-comentarios.md)

Copiá [.env.example](../../.env.example) a .env para configurar rutas, puertos, límites y dirección de base de datos. También podés indicar --env-file con un archivo externo. El demo conserva su base separada.

- [Documento funcional](../documento-funcional.md)
- [Documento técnico, configuración y MER](../documento-tecnico.md)
- [Auditoría inicial](../auditoria-inicial.md)
- [Informe de validación Windows y Ubuntu](../informe-validacion.md)

Para instalar el modo compartido con inicio de sesión HTTPS, seguí la [guía del servidor](../servidor.md).

En Windows y Ubuntu, podés ejecutar desde código fuente con `uv sync --locked --extra youtube` y `uv run --no-sync echoscope-web`. Agregá `--demo` para practicar. La aplicación web escucha en la propia computadora. Si el puerto está ocupado, indicá otro con `--port 8770`. La interfaz anterior sigue disponible con `uv run --no-sync echoscope-desktop` o `EchoScopeRadar.exe --desktop`.

El modo de terminal y los comandos de las secciones siguientes sirven para operación técnica.

## Demo local

Requiere Python 3.12 y `uv`. Los mismos comandos funcionan en Windows Terminal y Ubuntu.

```sh
uv sync --locked
uv run echoscope demo
```

El demo ejecuta dos tareas periódicas y un chat en vivo simulado. Inyecta un fallo transitorio en reseñas, una desconexión recuperable en el chat y mensajes repetidos en los límites de lote. Podés probarlo sin interfaz con `uv run echoscope demo --headless --seconds 10`.

| Tecla | Acción |
|---|---|
| Tab / Shift+Tab | Cambiar de panel |
| Flechas / Enter | Seleccionar un mensaje y abrir sus detalles |
| P / R / G | Pausar o reanudar la tarea seleccionada o todas las tareas |
| C | Ver ciclos y cambiar intervalo, habilitación o estado |
| F / M / A | Filtrar, ampliar el panel o enfocar alertas |
| Espacio / Repág / Fin | Congelar la vista, cargar historial o volver a los últimos mensajes |
| Q | Salir |

La TUI usa el mismo motor que `run`. Al salir de una TUI integrada también termina su motor local. El comando `run` funciona de forma autónoma y se detiene con Ctrl+C o SIGTERM cuando el sistema lo entrega. Cada base admite un solo motor escritor. `status`, `history` y `replay` pueden consultar esa base mientras está activa.

## Fuentes configurables

Guardá el ejemplo incorporado como `radar.yaml` y revisá los recursos antes de habilitarlos. En Ubuntu o PowerShell 7 se puede redirigir directamente. En Windows PowerShell 5 usá `| Set-Content -Encoding UTF8 radar.yaml`.

```sh
uv run echoscope config example --name public > radar.yaml
uv run echoscope config validate radar.yaml
uv run echoscope config apply radar.yaml
uv run echoscope job run-once usgs
uv run echoscope history --source usgs --limit 3
uv run echoscope console
```

El Atom del [U.S. Geological Survey](https://earthquake.usgs.gov/earthquakes/feed/v1.0/atom.php) ofrece reportes de sismos y sirve para verificar tráfico real sin registro. Para comentarios o reseñas, configurá un RSS 2.0 o Atom del sitio autorizado y, si corresponde, `kind: COMMENT` o `kind: REVIEW` dentro de `params`. Usá un dominio HTTPS público. Las entradas necesitan un ID, GUID o enlace estable. El conector procesa el texto publicado por el feed, usa ETag y Last-Modified cuando existen y conserva el enlace de origen.

Para un feed protegido, agregá `credential: {kind: bearer, env: ECHOSCOPE_FEED_TOKEN}` a la fuente y cargá esa variable en el entorno del proceso desde tu gestor de secretos. `echoscope doctor` informa si la referencia tiene un valor. `echoscope doctor --network usgs` realiza una lectura diagnóstica explícita. Dejá pasar al menos 60 segundos entre lecturas de prueba de USGS.

Para YouTube Live instalá `uv sync --locked --extra youtube`. En el ejemplo, cambiá `video_id` por el ID de un directo y habilitá la tarea `directo`. Inyectá una clave de proyecto en `ECHOSCOPE_YOUTUBE_KEY` o seleccioná `kind: oauth` y una variable con un token vigente. La clave o token deben tener acceso a la API de YouTube. Volvé a aplicar el archivo con el motor detenido y abrí la consola. Un chat pendiente, cerrado, sin permisos o limitado por cuota se muestra como estado operativo. Un hueco posible después de una reconexión aparece como `CAPTURA PARCIAL`. Los chats de YouTube se guardan en la base; el perfil incorporado conserva siete días. Los conectores no persistentes de otras clases conservan una ventana de sesión de hasta 200 mensajes por tarea. [Guía oficial de YouTube Live](https://developers.google.com/youtube/data/live/streaming-live-chat)

La cobertura depende del recurso y del acceso que ofrece cada proveedor. La mesa web incluye comentarios de videos y chat de directos de YouTube. Instagram Live, Twitch y otros conectores de plataforma pertenecen a los siguientes hitos.

## Operación y datos

```sh
uv run echoscope status --executions
uv run echoscope history --job usgs --text Alaska --limit 25
uv run echoscope replay --source usgs --after 0 --limit 50
uv run echoscope replay --rules radar.yaml --rule-set avisos --limit 50
```

La operación usa PostgreSQL externo; la práctica utiliza el esquema separado `radar_practice`. SQLite se conserva como origen de importación y para usos explícitos de compatibilidad. `config apply` reemplaza la configuración activa de forma atómica. Los cambios de intervalo o reglas conservan el cursor de una tarea. Los cambios de recurso, conector o credencial referenciada reinician su cursor. `job clone ID NUEVO_ID` crea una tarea independiente y deshabilitada inicialmente.

El historial y el replay leen solo datos locales que siguen dentro de su retención. `--rules` y `--rule-set` ensayan reglas en memoria. La retención de las fuentes persistentes es de 30 días por defecto y se puede acortar con `retention_days`. Con el motor detenido, `echoscope data purge --source ID` elimina las capturas locales y sus alertas derivadas. Si la fuente vuelve a entregar el mismo contenido en un ciclo posterior, puede volver a capturarse. Revisá la política aplicable y los respaldos antes de habilitar una fuente real.

## Desarrollo y verificación

```sh
uv sync --locked --extra youtube
uv run ruff check src tests
uv run pytest -m 'not internet and not performance'
```

Para verificar el feed público desde un entorno con red, definí `ECHOSCOPE_TEST_INTERNET=1` y ejecutá `uv run pytest -m internet`. Para ejecutar la carga reproducible de diez tareas y 10.000 mensajes, definí `ECHOSCOPE_TEST_LOAD=1` y ejecutá `uv run pytest -s -m performance`. La prueba mide la actualización de paneles visibles y la navegación bajo carga usando Textual Pilot.

Las migraciones PostgreSQL están en `src/echoscope/storage/postgres_migrations/` y se aplican explícitamente con el rol de migración. Las migraciones SQLite históricas se conservan en `src/echoscope/storage/migrations/`. Hacé un respaldo antes de actualizar una base existente. El workflow de CI instala desde el lockfile y ejecuta las pruebas locales en Windows y Ubuntu.

El conector de YouTube incluye un subconjunto compatible del esquema protobuf publicado por Google. Se puede regenerar con `grpcio-tools` 1.85.1 y `python -m grpc_tools.protoc -I src --python_out=src src/echoscope/connectors/stream_list.proto`. [Código de ejemplo y licencia](https://developers.google.com/youtube/data/live/streaming-live-chat)

La pestaña **Métricas** muestra seis paneles actualizados cada diez segundos, con período, cantidad, filtro de fuente y barras o tabla independientes. Cuenta publicaciones únicas almacenadas según captura; una palabra cuenta una vez por publicación. La tabla de palabras se restringe a la lista blanca actual. Los gráficos no incluyen mensajes temporales que no se guardan en la base.

Cada publicación conserva una única entrada con su última edición. Noticias de medios diferentes siguen siendo publicaciones diferentes. La ingesta guarda solo coincidencias de la lista blanca. **Descartar elimina el contenido, sus coincidencias y versiones**; se guarda únicamente una huella de identificación para impedir su recolección posterior. Los datos anteriores sin coincidencias no se eliminan automáticamente por cambiar la lista blanca.

Referencias evaluadas antes de estos cambios: [Media Cloud](https://github.com/mediacloud/web-search), herramientas públicas de análisis de prensa (Apache-2.0), y [twarc](https://github.com/docnow/twarc), recolector de Twitter cuyo README informa falta de soporte activo. Se mantienen los conectores locales; no se incorporó código de esos proyectos.

Métricas 0.18.0 incorpora gráficos de línea, dona, puntos, apilados, rankings y tablas exactas. Cada panel conserva filtros y tipo de gráfico en ese navegador. El resumen general usa siete días calendario UTC; los filtros de los paneles son independientes. Los porcentajes se calculan sobre el total del período y las categorías no mostradas por el límite se agrupan como Otras. Los temas de la lista blanca pueden solaparse, por eso se comparan por cantidad de publicaciones y no como porcentajes de una dona.

Criterios visuales consultados: [Tableau](https://www.tableau.com/es-mx/learn/articles/data-visualization), [Neil Patel](https://neilpatel.com/es/blog/como-utilizar-la-visualizacion-de-datos/), [Claus Wilke](https://clauswilke.com/dataviz/introduction.html) y [GoodData](https://www.gooddata.ai/blog/what-is-data-visualization/). Gráficos SVG locales con valores accesibles, sin servicios externos de visualización.

En Métricas, **Distribución** permite tres filas o una a tres columnas. Los cuadros se mueven con flechas o arrastrando ⠿; Ancho cambia su extensión y el borde inferior permite cambiar el alto. Ampliar cuadro y Ampliar pantalla restauran con Escape. Restablecer distribución recupera el diseño inicial. Estas preferencias se guardan por navegador.

Fuentes permite marcar **Recurrente** o **Transitoria** y definir revisión entre 1 y 365 días. Verde indica vigencia; amarillo, al menos 70 % del plazo; rojo, plazo cumplido o edad desconocida. La edad se calcula en días completos desde el alta. Para fuentes antiguas se muestra el primer registro de ejecución conocido como fecha observada, que puede ser posterior al alta real; si no existe se informa desconocida. La revisión no borra ni desactiva fuentes automáticamente: Editar y Quitar permiten actuar conservando el historial existente.

La **Agenda de directos programados**, en Fuentes, necesita una clave de YouTube válida en Claves API. Alterna una búsqueda pública por temas y búsquedas en los canales configurados; los términos se rotan cuando exceden 12 o 450 caracteres. Obtiene hasta 25 resultados por búsqueda y revalida también hasta 50 emisiones de la agenda previa y los directos concretos habilitados. Consulta cada 30 minutos mientras el motor está activo, aunque el navegador esté cerrado; el botón respeta el mismo límite para proteger la cuota. Los fallos muestran estado y conservan la caché con la fecha de última consulta correcta. No garantiza una lista exhaustiva: los horarios los fija el proveedor, pueden cambiar y las emisiones privadas no están disponibles. Las redes sin conector no se presentan como agendas verificadas. Seguir este directo abre el alta como fuente transitoria, pendiente de inicio.
