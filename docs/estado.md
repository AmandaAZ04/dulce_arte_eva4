# Estado verificable - 30 de noviembre de 2026

## Realizado

- Repositorio nuevo creado y código publicado, separado de la EVA anterior.
- JWT, permisos de equipo/cliente, cookies HttpOnly con CSRF y renovación implementados.
- Frontend exportable a seis páginas, conservando diseño y funciones originales.
- 42 pruebas ejecutadas y aprobadas con PostgreSQL en GitHub Actions; dos pruebas adicionales de tratamiento SAST se verifican en la ejecución posterior.
- Comprobaciones Django, migraciones, JavaScript, exportación y cfn-lint aprobadas.
- Plantilla CloudFormation y bootstrap preparados para EC2, RDS, S3, Gateway y CloudWatch.

Validación aprobada: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46535452706

SonarQube ejecutado: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46535452668 . Detectó siete observaciones; su tratamiento está en `sast_dast.md`. La corrección de seis métodos HTTP se somete a un nuevo análisis.

## En proceso o pendiente de evidencia

- SonarQube posterior: verificar correcciones y exportación de hotspots. No se considera cerrada automáticamente la observación CSRF del retorno externo de Webpay.
- Infraestructura AWS: preparada en código; aún no se acredita despliegue funcional.
- ZAP sobre URL desplegada, prueba real de throttling y capturas AWS: pendientes del despliegue.
- Snapshot manual y recuperación: pendientes; la ampliación cada siete horas solo está propuesta.

No se declara la evaluación terminada mientras falten evidencias reales de AWS y DAST.
