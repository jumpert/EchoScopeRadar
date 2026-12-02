# Estado de validación · 0.20.1

Revisión documental: 1 de diciembre de 2026. Este informe consolida resultados registrados en esta conversación y en el repositorio; la revisión de documentos no repite por sí sola las pruebas ni certifica un despliegue productivo.

| Comprobación | Evidencia disponible | Alcance |
|---|---|---|
| Batería Windows con PostgreSQL temporal | 95 aprobadas, 2 excluidas, 2 advertencias; 47,54 s | Casos, importación, aislamiento, lógica y HTTP; no proveedores reales |
| Aceptación local | CLI, reinicio, HTTP, temas, PDF y cierre aprobados | Datos simulados y compatibilidad SQLite |
| Interfaz | Casos plegables, guía y desplazamiento de reportes inspeccionados | Revisión visual puntual, no recorrido automatizado completo |
| Compilación 0.20.1 Windows | Finalizada | No se registró una prueba completa del nuevo ZIP contra PostgreSQL |
| Compilación 0.20.1 Linux | Finalizada con batería funcional | Las integraciones PostgreSQL sin URL de prueba se omiten; no equivale a 95 pruebas PG Linux |
| Paquete Linux 0.20.1 | Arranque, 4 capturas simuladas, salida 0, sintaxis del instalador | Contenedor x86_64; compatibilidad SQLite explícita |
| Carga | p95 de visualización 2,332 s; teclado 0,016 s en segunda ejecución | SQLite/Textual, objetivo de visualización incumplido; no web/PostgreSQL |

Los paquetes están en `dist/0.20.1/`. Incorporan los cambios de interfaz anteriores a la compilación, pero no la revisión documental posterior: para documentación vigente consultá el repositorio. Los paquetes 0.20.0 y sus comprobantes pertenecen a esa entrega.

## Pendientes

Recorrido automatizado integral de navegador: crear casos, cambiar listas, preparar y aprobar análisis, descargar PDF individual y general. También llamadas reales a IA, nueva auditoría de red de fuentes, carga PostgreSQL, perfilado de latencia y benchmark Linux de la interfaz actual. Las pruebas de proveedores simulados no demuestran disponibilidad, cuota o calidad reales.

[Benchmark fechado](benchmark-2026-12-01.md). Los informes anteriores se conservan en [histórico](historico/informe-validacion.md). No trasladar sus resultados ni auditorías de dependencias a la versión actual sin repetir las comprobaciones correspondientes.


## Verificación posterior de envíos IA

Se ejecutó una nueva batería con **107 pruebas aprobadas**, 2 optativas excluidas y 2 advertencias, en 40,90 s. Incluye integración HTTP con PostgreSQL temporal para cuota, alternativas, recuperación y PDF. [Detalle y límites](verificacion-envios-ia.md). No convierte las pruebas controladas en una validación de proveedores comerciales reales.
