# Documento funcional · 0.20.1

## Propósito y alcance

EchoScope recoge contenido accesible mediante conectores integrados, evalúa frases por caso y ayuda a revisar evidencia. No garantiza cobertura exhaustiva, acceso a redes sin integración ni exactitud del tono o de la síntesis de IA.

## Casos de uso

| Necesidad | Recorrido | Resultado |
|---|---|---|
| Abrir una investigación | Casos → Administrar → Nuevo caso | Asunto, lista versionada y fuentes asociadas |
| Comparar asuntos | Cambiar caso o Vista general | Evaluaciones por caso; subtotales superpuestos |
| Cambiar una frase | Seleccionar caso → Tema y acceso → Guardar | Nueva revisión sin borrar detecciones previas |
| Revisar un hallazgo | Seleccionar alerta → aplicar estado | Decisión y secuencia histórica |
| Volver a evaluar | Administrar → revisión y período | Evaluación retrospectiva separada |
| Concentrarse en la mesa | Proyección | Controles ocultos y asunto visible |
| Consultar evidencia | Base de datos → filtros → Consultar/exportar | Capturas persistidas del contexto seleccionado |
| Elaborar un informe | Inteligencia y reportes → período → evidencia → PDF | Informe individual o general |
| Añadir síntesis de IA | Probar proveedor → generar/importar → revisar → aprobar | Borrador trazable; incorporación explícita al PDF |

## Reglas del producto

Hasta tres casos no archivados, incluidos pausados. Archivar conserva historia. Las listas pertenecen al caso; las claves, al espacio de usuario. Una publicación puede tener distintas evaluaciones y decisiones según el caso. Descartar conserva evidencia en PostgreSQL. Eliminar un caso requiere confirmación explícita y es distinto de archivarlo.

El seguimiento continúa al cambiar de pestaña o cerrar el navegador mientras el proceso esté activo. Una pausa de caso no detiene otros casos. Pausar el seguimiento global detiene las consultas del espacio. Los límites de cuota, paginación y conectores se indican como cobertura o estado operativo.

## Reportes y limitaciones

El análisis local calcula cifras; la IA no modifica evidencia. El tono es una estimación separada de la valoración de amenaza. El reporte general contiene secciones por caso; los totales generales deduplican publicaciones. La aprobación registra contexto y autor. Los períodos no comparables explican su limitación.

[Operación paso a paso](uso-administrativo.md), [modelo y migración](postgresql-casos-reportes.md) y [validación disponible](informe-validacion.md).
