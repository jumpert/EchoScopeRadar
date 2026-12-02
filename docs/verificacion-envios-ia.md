# Verificación de envíos de IA

Revisión sobre el código 0.20.1 con cambios posteriores sin empaquetar. PostgreSQL 18 temporal y servidores HTTP locales controlados; no se usaron claves ni evidencia de la instalación operativa.

## Resultado

Batería completa: **107 aprobadas, 2 optativas excluidas, 2 advertencias aiohttp**, en 40,90 segundos. Ruff, sintaxis JavaScript y comprobación de diferencias sin errores.

Se probaron HTTP 200/402/429/401/403/500, clasificación de cuota/saldo, detención ante otros errores y ausencia del cuerpo privado del proveedor en mensajes. La integración HTTP con PostgreSQL preparó evidencia, simuló cuota con una respuesta HTTP 429 real de un servidor local, cambió al modelo alternativo, comprobó igualdad de instrucciones/evidencia enviadas, consultó estado durante el envío, recuperó resultado persistido, rechazó solicitudes duplicadas, aprobó el borrador y generó PDF de caso y general.

También se comprobaron agotamiento total, conservación de contexto, cancelación, tipos inválidos de identificador, falta de confirmación y alternativas desconocidas. Se corrigió un error de validación de identificadores que podía devolver error interno. La prueba SQL histórica quedó vinculada a su guía SQLite; una nueva prueba ejecuta la guía actual sobre PostgreSQL.

## Límites

Estas pruebas no demuestran acceso, gratuidad ni cuotas de una cuenta externa. No se hicieron llamadas reales a servicios comerciales ni un recorrido automatizado de todos los controles del navegador. El envío conserva evidencia e instrucciones, no una conversación libre. No hay reanudación automática tras caída completa del proceso. Los paquetes ya generados no incluyen estos cambios posteriores.
