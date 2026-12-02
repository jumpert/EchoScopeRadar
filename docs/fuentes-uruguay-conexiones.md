# Fuentes y formas de conexión · 0.20.1

| Recurso | Integración | Requisitos y límites |
|---|---|---|
| Noticias y foros | RSS/Atom o lectores de prensa integrados | URL accesible, ventana entregada por la fuente; token si el feed lo requiere |
| Comentarios de prensa | Feed, WordPress, Disqus, HTML estático o lector específico | Depende del sitio; Disqus requiere clave; no existe extracción universal |
| Videos y canales YouTube | YouTube Data API | Clave/token autorizado, paginación y cuota |
| Chat YouTube | Conector de directos | Chat elegible y permisos; depende de continuidad y disponibilidad |
| Hilo Bluesky | Respuestas públicas | Recurso público y ventana accesible |
| Descubrimiento web | Brave, Tavily, Serper y SearXNG configurado | Clave o servicio accesible; indexación no implica acceso a comentarios |
| Otras redes registradas | Preparación de acceso o almacenamiento de claves | Guardar URL/clave no habilita lectura autenticada sin conector |

Facebook, Instagram, X, TikTok, Threads, Reddit y otras plataformas registrables no deben presentarse como capturas verificadas solo por aparecer en el catálogo. El código y el estado de la fuente determinan la integración efectiva.

En Claves API elegí la credencial activa. Una clave puede usarse en los casos de tu espacio; las cuentas del servidor permanecen aisladas. Una propiedad declarada no concede permisos ni evita cuotas o restricciones del proveedor.

Las tablas de medios y resultados previos están en [antecedentes](historico/fuentes-uruguay-conexiones.md). Son observaciones históricas, no un certificado de acceso actual. [Procedimiento de validación](validacion-comentarios.md).
