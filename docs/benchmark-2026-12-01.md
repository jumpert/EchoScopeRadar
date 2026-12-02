# Evaluación y benchmark · 1 de diciembre de 2026

Entorno: Windows 11, Python 3.12.5. Las pruebas PostgreSQL usaron PostgreSQL 18 en un contenedor temporal; los datos operativos no se emplearon en ellas.

## Resultados

- Batería funcional sin pruebas de red ni carga: **95 aprobadas, 2 excluidas, 2 advertencias** en 47,54 s. Incluye pruebas de casos y PostgreSQL, aislamiento de cuentas y pruebas de inteligencia simulada. Las advertencias de aiohttp sugieren utilizar `web.RequestKey`.
- Aceptación local `scripts/validate-platform.py`: aprobó CLI, persistencia y reinicio, servidor HTTP, temas, PDF y cierre con datos simulados SQLite.
- Interfaz: verificados visualmente el selector plegable, la guía y el desplazamiento de reportes hasta los controles inferiores.
- Carga sintética: 10 fuentes y 10.000 mensajes persistidos en SQLite, interfaz textual Textual; se realizaron dos ejecuciones. La primera, concurrente con otras pruebas, midió p95 de visualización **1,469 s** y p95 de teclado **0,016 s**. La segunda, sin la batería de pruebas concurrente, midió **2,332 s** y **0,016 s**, respectivamente. En ambas se superó el objetivo de 1 s para visualización; el teclado cumplió el objetivo de 0,250 s. La aplicación operativa y otros procesos seguían funcionando en el equipo. Esto no mide rendimiento web, PostgreSQL ni proveedores reales y no permite aislar la causa de la latencia.

## Pendientes y limitaciones

No se completó una prueba automatizada integral de navegador que recorra crear casos, editar listas, preparar y aprobar análisis y descargar ambos PDF. Tampoco se ejecutaron llamadas reales a proveedores de IA, pruebas de red de fuentes, una prueba de carga sobre PostgreSQL o una medición Linux de esta revisión. Las opciones gratuitas dependen de cuenta, acceso, cuota, modelo y políticas del proveedor. Investigar la latencia de presentación bajo carga con un perfilador y repetir en un entorno controlado antes de establecer una capacidad operativa. Se generaron paquetes 0.20.1 Windows y Linux con los cambios de interfaz. Linux superó arranque, captura simulada y cierre; no se registró aceptación completa del nuevo ZIP Windows. La revisión documental posterior permanece en el repositorio y no modifica los archivos comprimidos ya generados. La ejecución funcional durante la compilación Linux no es un benchmark Linux.


Para el estado consolidado de 0.20.1 y la distinción entre compilación y benchmark, consultar [validación](informe-validacion.md). Los valores medidos arriba conservan su contexto original.
