# Consulta PostgreSQL y DBeaver · 0.20.1

Creá una conexión PostgreSQL en DBeaver usando host, puerto, base, usuario lector y contraseña de tu instalación. No supongas que el puerto del navegador (8765) es el puerto PostgreSQL. No se distribuyen contraseñas; `.runtime/DBManager.txt`, si existe en la computadora aprovisionada, es privado y no forma parte del paquete.

El rol lector debe tener USAGE del esquema y SELECT de las vistas autorizadas. Los nombres siguientes corresponden al espacio local; sustituí el esquema únicamente por uno autorizado:

```sql
SELECT * FROM radar_local.casos;
SELECT * FROM radar_local.capturas ORDER BY id DESC LIMIT 100;
SELECT * FROM radar_local.detecciones ORDER BY evaluado_utc DESC LIMIT 100;
SELECT * FROM radar_local.revisiones ORDER BY creado_utc DESC LIMIT 100;
```

`capturas` muestra fuente, captura UTC, tipo, autor, texto y enlace. `detecciones` incorpora caso, revisión, modo de evaluación, frase, término y método. Una captura puede producir varias filas de detección; contar filas no equivale a contar publicaciones. Las vistas no exponen la bóveda ni los verificadores de cuentas.

Los esquemas de usuario son `radar_` más los primeros 32 caracteres hexadecimales del SHA256 del nombre exacto. La cuenta administrativa debe verificar permisos; no se deben conceder vistas de otro usuario por compartir la misma base.

La aplicación conserva SQLite como origen de importación. Para inspeccionar un archivo anterior usá una conexión SQLite de solo lectura; las consultas PostgreSQL de esta guía no son SQL SQLite. No abras el origen en escritura antes de importar. [Migración y respaldo](postgresql-casos-reportes.md).
