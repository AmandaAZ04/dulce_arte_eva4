# Respaldos y recuperación desde el panel

La sección **Respaldos** del equipo permite crear, descargar, importar y restaurar copias cifradas de los datos del negocio. Cada escritura exige JWT de equipo, CSRF cuando corresponde y la contraseña actual del administrador. Restaurar exige además escribir RESTAURAR y crea automáticamente una copia del estado anterior.

## Dos mecanismos complementarios

| Mecanismo | Qué protege | Recuperación |
| --- | --- | --- |
| RDS automático y snapshots | Base de datos completa, incluidas cuentas | Recuperación de RDS hacia una instancia nueva; conserva los requisitos de la evaluación |
| Copia portable .dar del panel | Tablas del negocio: recetas, ingredientes, pedidos, materiales, pagos, movimientos, avisos e historial | Restauración transaccional desde el panel; mantiene cuentas, contraseñas, permisos y sesiones actuales |

La copia del panel es completa respecto de los datos del negocio, **no incremental**. Los respaldos incrementales de infraestructura y la recuperación puntual corresponden a RDS. No se implementa una programación propia cada siete horas; esa ampliación se explica separadamente.

## Uso

1. Entrar como equipo y seleccionar Respaldos.
2. Crear respaldo y confirmar la contraseña actual. Descargar el archivo .dar y conservarlo fuera de la EC2.
3. Para una copia descargada, usar Importar copia. La aplicación valida su autenticidad, instalación de origen y versión antes de aceptarla.
4. Seleccionar Restaurar en la copia elegida, introducir la contraseña y escribir RESTAURAR. Los datos posteriores de negocio serán reemplazados.
5. Si se necesita volver al estado anterior, recuperar la copia etiquetada Antes de una recuperación.

No se piden claves de AWS ni la contraseña maestra de RDS. No se almacenan contraseñas ingresadas en el formulario. La clave de cifrado se deriva de SECRET_KEY con separación de propósito; debe conservarse la configuración segura de esa instalación para poder recuperar sus archivos. Una copia .dar no sustituye los snapshots de RDS.

## Consistencia y controles

- pg_dump usa una instantánea PostgreSQL exportada en REPEATABLE READ, compartida con los conteos y el manifiesto.
- El archivo usa cifrado autenticado Fernet de cryptography; la firma se verifica antes de interpretar el contenido.
- Solo se exportan las tablas api_*; no se exportan usuarios, hashes, permisos, sesiones ni tokens.
- Antes de restaurar se comprueban migraciones, versión principal de PostgreSQL y cuentas referenciadas.
- pg_restore utiliza una única transacción. Un fallo no deja tablas parcialmente recuperadas.
- Las operaciones se excluyen mediante bloqueo de archivo entre workers. Durante la recuperación las demás llamadas de API reciben mantenimiento temporal.
- Se conserva una auditoría de acciones sin claves, contenidos de registros ni contraseñas.
- Límites del formato de evaluación: 4 MB de dump comprimido, 6 MB de archivo cifrado y 30 copias por servidor. Para volúmenes mayores corresponde usar RDS.
- La recuperación de pagos a una fecha anterior requiere revisar su coherencia con el proveedor externo. Webpay continúa en integración.

## Despliegue Ubuntu

Ejecutar como operador del servidor, mediante el canal administrativo existente:

1. Instalar dependencias de requirements-eva4.txt.
2. Ejecutar bash deploy/aws/install_backup_support.sh. Instala clientes PostgreSQL 18 desde el repositorio oficial y verifica la huella de su clave de firma.
3. Ejecutar configure_backend.py con la URL HTTPS del frontend. Prepara el directorio privado y la escritura limitada del servicio.
4. Publicar los estáticos actualizados y exportar el frontend; actualizar la configuración Nginx del backend incluida.

No requiere ampliar permisos IAM de la aplicación. El usuario de base de datos existente sigue limitado a la base de este proyecto.

## Validación

api.test_backups incluye controles de permisos, contraseña, CSRF, confirmación, archivo manipulado y bloqueo concurrente. Su prueba PostgreSQL usa exclusivamente la base temporal de pruebas: crea una copia real, cambia datos, los restaura, conserva las cuentas y recupera la copia automática previa para demostrar reversibilidad.

## Fuentes oficiales

- https://www.postgresql.org/docs/18/app-pgdump.html
- https://www.postgresql.org/docs/18/app-pgrestore.html
- https://www.postgresql.org/download/linux/ubuntu/
- https://cryptography.io/en/stable/fernet/
- https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.html
- https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_RestoreFromSnapshot.html

La publicación de estáticos en S3 utiliza PutObject y conserva el versionado. No necesita permiso DeleteObject para actualizar archivos.
