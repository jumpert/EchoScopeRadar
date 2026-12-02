# Consulta visual y prensa · 0.20.1

En Base de datos elegí filtros de fechas, fuentes, tipos, texto y coincidencias, y ejecutá Consultar. Abrí un resultado para ver contenido y procedencia. La consulta usa el espacio autenticado y el contexto de caso; cambiar de caso invalida la vista anterior. La tabla es de lectura, sin SQL libre ni exposición de secretos.

CSV, Excel y PDF exportan la consulta conforme a los límites del servicio; si se exceden, acotá filtros. Volvé a consultar tras cambiar filtros. La consulta no incluye contenido que nunca se persistió. Las exportaciones de datos son distintas de los informes de inteligencia por caso o generales.

La prensa puede descubrirse por tema, por todas las publicaciones o como recurso propio declarado. El acceso depende del feed, HTML estático, WordPress, Disqus o lector específico integrado. Los estados distinguen sin acceso, comentarios no disponibles y cobertura parcial. No se deduce falta de comentarios a partir de un bloqueo de lectura.

Las evaluaciones PostgreSQL conservan la revisión aplicada, el texto evaluado y decisiones posteriores. Las publicaciones compartidas pueden aparecer en varios casos. Descartar no elimina esa evidencia; la eliminación explícita de un caso sí modifica sus relaciones históricas.

[Fuentes y conexiones](fuentes-uruguay-conexiones.md), [uso de reportes](uso-administrativo.md) y [validación](informe-validacion.md).
