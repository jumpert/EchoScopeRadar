# Servidor compartido · 0.20.1

El modo servidor requiere PostgreSQL, HTTPS, certificado y clave TLS, origen exacto y clave maestra estable. Cada cuenta tiene fuentes, credenciales, casos y decisiones aislados. Los casos de esa cuenta sí comparten su bóveda. El inicio automático local de Windows no equivale a un servicio anterior al inicio de sesión.

## Preparación administrativa

1. Instalá dependencias o paquete y configurá la URL PostgreSQL. Con el rol de migración ejecutá `database init` para preparar `radar_auth` y el espacio local. Seguí [roles y migración](postgresql-casos-reportes.md).
2. Por cada usuario ejecutá `database init --username analista`. Esto prepara un esquema cuyo nombre es `radar_` más los primeros 32 caracteres SHA256 del nombre exacto. Concedé permisos del rol de aplicación sobre los esquemas que deba operar.
3. En una terminal interactiva ejecutá `uv run --no-sync echoscope-web --env-file RUTA_ENV --server-dir RUTA_PRIVADA --set-password analista`. Pide la contraseña dos veces y guarda el verificador en PostgreSQL. Reiniciá el servidor después de cambios de cuentas.
4. Configurá `ECHOSCOPE_SERVER_DIR`, `ECHOSCOPE_ORIGIN`, `ECHOSCOPE_BIND`, `ECHOSCOPE_TLS_CERT`, `ECHOSCOPE_TLS_KEY`, `ECHOSCOPE_MASTER_KEY` y `ECHOSCOPE_DATABASE_URL`. Los nombres completos están en `.env.example`. La clave maestra debe ser Fernet válida de 32 bytes codificados en base64 y conservarse entre reinicios.
5. Iniciá `uv run --no-sync echoscope-web --env-file RUTA_ENV --no-browser`. El origen HTTPS debe coincidir con la dirección del navegador; DNS y certificados se administran por separado.

Para migrar cuentas anteriores, `database import-accounts` lee `accounts.sqlite` y requiere destino de cuentas vacío. Importá los datos de cada usuario en su esquema preparado. No se convierten archivos por usuario simplemente al iniciar el servidor.

## Seguimiento y servicio

Iniciar seguimiento guarda la intención de captura por cuenta. El arranque recupera espacios activos; una pausa explícita evita su recuperación. Cerrar sesión no equivale a pausar seguimiento. Los límites de espacios, sesiones y concurrencia son configurables.

`deploy/echoscope.service` es una plantilla con rutas de ejemplo para Linux. El instalador portable usa otro nombre de unidad: [distribuciones](inicio-automatico-y-distribuciones.md). Windows permite configurar una tarea bajo una cuenta autorizada; no se instala una tarea de sistema solo al extraer el ZIP.

Respaldá PostgreSQL y la configuración del servicio, certificados y clave maestra por separado. No publiques la bóveda ni uses el rol lector para administrar cuentas. La validación de aislamiento existente no es una auditoría de seguridad completa: [informe](informe-validacion.md).
