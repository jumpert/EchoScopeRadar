# Validación de comentarios · 0.20.1

## Procedimiento para una fuente

1. Prepará un recurso autorizado y elegí el tipo integrado en Fuentes. Asociá la fuente al caso correcto.
2. Si necesita credencial, seleccioná la clave activa del proveedor en Claves API. Verificá acceso sin copiar secretos al informe.
3. Consultá la fuente y registrá hora, recurso, estado, cuota o errores. Distinguí cero comentarios de ausencia de acceso.
4. Revisá título, autor, enlace, texto, padre de respuesta y cobertura cuando el proveedor los entregue. Contrastá las coincidencias con la lista del caso.
5. Repetí un ciclo para revisar cursor y duplicados, y una reapertura para comprobar persistencia. No afirmes cobertura completa si hubo paginación pendiente o reconexión.

La propiedad del recurso es declarada por el operador. Por tema, Todas las publicaciones y Cuenta propia tienen alcances distintos. El texto disponible puede no equivaler a toda la conversación.

Las pruebas automatizadas incluyen contratos y simulaciones, y no prueban por sí solas acceso real de una cuenta. Los conteos reales anteriores de YouTube, WordPress y medios se conservan en [histórico](historico/validacion-comentarios.md). No se han repetido todas esas consultas para 0.20.1. [Resultados actuales y pendientes](informe-validacion.md).
