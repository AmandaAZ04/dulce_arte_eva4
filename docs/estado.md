# Estado verificable - 1 de diciembre de 2026

## Realizado

- Aplicación desplegada y comprobada por HTTPS, con frontend y backend en instancias diferentes.
- 54 pruebas PostgreSQL aprobadas en la versión final, además de comprobaciones Django, migraciones, exportación, JavaScript y cfn-lint.
- 24 comprobaciones contra el despliegue real: JWT, permisos, renovación y revocación, CRUD de inventario y recetas, movimientos auditables, CSRF, cookies seguras y persistencia PostgreSQL con TLS.
- Acceso de administración verificado después de retirar el permiso temporal sobre la credencial maestra de la base.
- Sección Respaldos disponible para el equipo: crear, descargar, importar y recuperar copias cifradas de datos del negocio, conservando cuentas y contraseñas.
- Recuperación y deshacer recuperación probados en la base temporal de PostgreSQL. Catorce comprobaciones adicionales verificadas contra el despliegue, sin restaurar ni alterar sus datos de negocio.
- Límite de solicitudes verificado con respuestas permitidas y rechazadas.
- Acceso a estáticos permitido mediante la distribución y rechazado de forma anónima directa.
- Respaldo automático y snapshot manual comprobados en estado disponible.
- Alarma de CPU configurada y comprobada.
- SonarQube: Quality Gate OK, cero hotspots y una observación Webpay mantenida y revisada.
- ZAP Baseline ejecutado antes y después de las correcciones: segunda pasada con 61 reglas aprobadas, cero FAIL y siete avisos analizados en `sast_dast.md`.

La información detallada del entorno se entrega privadamente a la autora. Este resumen público omite direcciones del despliegue, identificadores de infraestructura y credenciales.

## Límites de la verificación

- ZAP se ejecutó sin sesión del equipo; las comprobaciones autenticadas se realizaron por separado.
- S4502 y los avisos residuales de ZAP están documentados; no se declara ausencia total de riesgos.
- No se ejecutó restauración desde el snapshot ni la ampliación opcional de copias cada siete horas.
- SNS no tiene una suscripción de correo confirmada.
- Las capturas y la demostración oral deben prepararse con el entorno real, ocultando datos de acceso.

El mecanismo del panel, sus límites y su diferencia respecto de los respaldos completos de RDS se explican en `respaldos.md`. Resultados resumidos sin datos del entorno: `../evidencias/respaldos_validacion.json`.
