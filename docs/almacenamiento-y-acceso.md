# Almacenamiento y acceso · 0.20.1

PostgreSQL externo contiene configuración, casos, revisiones, capturas, evaluaciones, decisiones, bóvedas cifradas y cuentas. Las rutas SQLite y los tamaños medidos en noviembre son antecedentes, no la ubicación vigente de la base operativa.

El espacio local usa por defecto `radar_local`; la práctica usa `radar_practice`. El servidor usa `radar_auth.account` para cuentas y un esquema por usuario. Compartir motor no comparte sus datos. El directorio local de aplicación conserva configuración, registros y material de cifrado; su ruta depende del usuario y de `ECHOSCOPE_DATA_DIR`.

## Conservación

La retención automática del adaptador PostgreSQL no purga evidencia de casos. Descartar registra una decisión reversible. El borrado explícito del caso elimina sus relaciones y limpia contenido que ningún otro caso utiliza. No prometas limpieza por antigüedad, compactación de archivos o páginas WAL de SQLite sobre PostgreSQL. La compatibilidad SQLite tiene otras reglas y no define la operación actual.

## Consulta y respaldo

La pestaña Base de datos consulta registros del espacio y contexto. Para DBeaver usá una conexión PostgreSQL con rol lector y las vistas documentadas en [consulta SQL](consulta-base-datos.md). No compartas conexiones de propietario ni credenciales de bóveda.

`database backup` usa pg_dump y abarca toda la base, incluidas cuentas y otros esquemas. `database restore` exige destino vacío y URL explícita. Guardá por separado la clave maestra: el dump no basta para recuperar secretos cifrados. DPAPI de Windows está ligado a la cuenta; Linux utiliza archivo privado salvo clave maestra explícita. [Procedimiento](postgresql-casos-reportes.md).

No hay una capacidad certificada ni un cupo reservado: monitorizá disco y crecimiento en el servidor PostgreSQL. Los números de [antecedentes](historico/almacenamiento-y-acceso.md) conservan su fecha original y no son un inventario actual.
