# Guía técnica y de operación

EchoScope Radar 0.20.1 permite monitorear fuentes públicas y analizar resultados por caso. La interfaz se abre en el navegador local. PostgreSQL es un servicio independiente y debe estar disponible antes de iniciar la aplicación.

## Uso habitual

1. Configurá la conexión y migraciones siguiendo [PostgreSQL, casos y reportes](postgresql-casos-reportes.md).
2. En Administrar casos y listas, creá hasta tres casos operativos. Indicá asunto, frases y fuentes. Una fuente puede compartirse entre casos.
3. Elegí una pestaña de caso para consultar sus resultados o Vista general para el panorama consolidado. Las publicaciones pueden aparecer en más de un caso.
4. En Tema y acceso editá la lista del caso seleccionado; las variantes de una frase se separan con `|`. Las revisiones anteriores quedan registradas.
5. En Claves API configurá las credenciales disponibles para el espacio de usuario. Se comparten entre sus casos.
6. Para proyectar los resultados, elegí Proyección; Escape vuelve a la vista normal. Pausar un caso no detiene los demás.
7. En Inteligencia y reportes elegí período y caso. Revisá la evidencia y cualquier síntesis antes de aprobarla o incluirla en PDF.

## Arquitectura

La interfaz HTML, CSS y JavaScript se comunica con el servidor web aiohttp de Python mediante API local. La capa de aplicación coordina conectores, reglas, captura y reportes. SQLAlchemy con asyncpg almacena en PostgreSQL casos, revisiones, capturas y evaluaciones; psycopg gestiona operaciones síncronas de cuentas y restauración. Alembic administra las migraciones PostgreSQL. ReportLab genera PDF. Las credenciales se cifran y permanecen asociadas al espacio de usuario.

Python soportado: 3.12. Los rangos de dependencias están en `pyproject.toml` y las versiones resueltas en `uv.lock`. Windows y Linux x86_64 disponen de paquetes portables; Linux requiere glibc 2.36 o posterior. Las instrucciones de compilación y arranque automático están en [distribuciones](inicio-automatico-y-distribuciones.md).

## Mantenimiento y verificación

Antes de actualizar, hacé un respaldo PostgreSQL con las herramientas documentadas y comprobá su restauración en una base independiente. El origen SQLite se importa en lectura y debe conservarse hasta verificar la migración. Las pruebas automatizadas se ejecutan con `uv run --no-sync pytest -q -m "not internet and not performance"`; las pruebas PostgreSQL requieren `ECHOSCOPE_TEST_PG_URL` apuntando a una base de prueba descartable. Los proveedores externos requieren credenciales y disponibilidad de red, y la salida de IA necesita revisión humana.

## Opciones de IA y ejemplo

En Inteligencia y reportes, elegí un caso, fechas y zona; prepará la evidencia y revisala. Para el PDF local no es obligatorio utilizar IA. Si necesitás síntesis, configurá la clave en Claves API y elegí una sugerencia en Proveedor y modelo: Gemini usa la clave Gemini; Groq y OpenRouter usan la clave Compatible con OpenAI; Ollama usa un servidor y modelo instalados localmente. La clave compatible debe corresponder al servicio seleccionado. Probá la conexión antes de enviar evidencia.

Los modelos y tarifas pueden cambiar: [Gemini](https://ai.google.dev/gemini-api/docs/pricing), [Groq](https://console.groq.com/docs/rate-limits), [OpenRouter](https://openrouter.ai/collections/free-models) y [Ollama](https://github.com/ollama/ollama). Las opciones no acreditan acceso ni cuota gratuita de una cuenta concreta; OpenAI y Anthropic pueden requerir facturación para API. Revisá las condiciones de privacidad y contenido antes de enviar información.

Ejemplo: elegí el caso, indicá el primer y último día del mes y `America/Montevideo`, seleccioná Preparar evidencia, revisá las referencias y prepará el PDF. Para incorporar IA, generá una respuesta, elegí el borrador, corregilo y aprobalo antes de seleccionar la síntesis en el reporte.
