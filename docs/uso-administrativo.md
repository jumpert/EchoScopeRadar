# Guía administrativa · 0.20.1

## Preparar el trabajo

La instalación debe tener PostgreSQL disponible; seguí [instalación](inicio-automatico-y-distribuciones.md) y [migración](postgresql-casos-reportes.md). Abrí la aplicación y desplegá **Casos**. Su encabezado indica el contexto actual; Vista general reúne resultados de varios casos.

1. Entrá a Administrar casos y listas. Elegí Nuevo caso o uno existente.
2. Indicá asunto, estado y lista blanca: una frase por línea; variantes como `Ejército | ejersito`. Seleccioná las fuentes, individualmente o con Seleccionar todas.
3. Guardá. Cada caso conserva su propia revisión. Hay hasta tres casos no archivados; archivar conserva historial y libera un lugar.
4. Seleccioná el caso en el desplegable para trabajar sobre él. En Tema y acceso se edita su lista. Vista general no permite editar una lista única.
5. En Claves API cargá y seleccioná la credencial del proveedor. Los casos de tu espacio pueden compartirla; otras cuentas no.

## Monitorear y revisar

Pausar un caso detiene nuevas evaluaciones para él. Una fuente compartida continúa si otro caso la necesita. Congelar vista inmoviliza la pantalla; no pausa la captura. En Proyección se oculta la configuración de casos y se indica el asunto arriba. Escape vuelve a la vista habitual.

Usá las fechas y filtros de la mesa para delimitar resultados. Las alertas distinguen coincidencia, severidad, tono estimado y decisión humana. Verificadas, Amenazas, Descartadas y Sin verificar son decisiones revisables. Descartar en PostgreSQL oculta la evidencia en la vista habitual; no la destruye. Una frase retirada sigue siendo interpretable por su revisión histórica.

Para incorporar fuentes, elegí un tipo integrado y un recurso accesible. La cuenta propia es declarada por el operador y no concede permisos adicionales. Revisá estado y cobertura: una ventana parcial o un error de acceso no demuestra ausencia de comentarios.

## Inteligencia y reportes

Elegí caso, fechas y zona horaria, por ejemplo el mes a analizar y `America/Montevideo`. Prepará evidencia y revisá referencias. La opción general prepara paquetes con un corte común. El PDF local no necesita IA.

Para IA, elegí proveedor, modelo y dirección cuando corresponda; seleccioná la clave en Claves API y probá la conexión. Generá una síntesis o exportá el paquete para intercambio manual. Revisá el borrador, editá hechos y referencias, y aprobá o rechazá antes de elegir la síntesis para el PDF. La pestaña contiene una guía desplegable con ejemplo. Las opciones sugeridas no garantizan cuota gratuita ni calidad.

## Cierre y conservación

Cerrar la pestaña no equivale a detener el proceso. Usá Cerrar EchoScope y elegí detener captura para apagarlo. Suspender o apagar el equipo interrumpe la captura. El historial de casos permanece hasta eliminación explícita; la copia de respaldo y la clave de cifrado son responsabilidad del administrador. [Consulta y exportación](consulta-visual-y-prensa.md).

## Seguimiento de envíos IA

Antes de enviar, podés actualizar las conexiones probadas y seleccionar hasta tres alternativas en el orden mostrado. La confirmación autoriza enviar la misma evidencia a esos servicios si el anterior devuelve cuota o saldo insuficiente. La prueba de cada conexión debe seguir vigente; las tarifas y claves activas dependen de tu cuenta. Para Groq/OpenRouter revisá que la clave compatible corresponda al servicio; no hay una clave distinta guardada por perfil de conexión.

El indicador muestra espera, cambio de modelo y guardado; el registro conserva hora, proveedor, modelo y resultado. Contexto significa paquete, instrucciones y versión, no una conversación de chat libre. Si todos agotan cuota, el contexto permanece: configurá otra conexión y volvé a enviar el paquete. Consultar último envío recupera el registro del navegador actual. No se reanuda automáticamente después de un reinicio del servidor; un envío interrumpido debe comprobarse antes de repetirlo. No se garantiza acceso gratuito.
