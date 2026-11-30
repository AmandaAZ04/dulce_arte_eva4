# Estado verificable - 30 de noviembre de 2026

## Realizado

- Repositorio nuevo creado y código publicado, separado de la EVA anterior.
- JWT, permisos de equipo/cliente, cookies HttpOnly con CSRF y renovación implementados.
- Frontend exportable a seis páginas, conservando diseño y funciones originales.
- 44 pruebas ejecutadas y aprobadas con PostgreSQL en GitHub Actions.
- Comprobaciones Django, migraciones, JavaScript, exportación y cfn-lint aprobadas.
- Plantilla CloudFormation y bootstrap preparados para EC2, RDS, S3, Gateway y CloudWatch.

Validación aprobada: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46536165958

SonarQube inicial detectó siete observaciones. La ejecución posterior https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46536165837 confirmó seis corregidas y una mantenida con justificación: la excepción CSRF del retorno externo Webpay. Registró cero hotspots y Quality Gate OK. El análisis y sus límites están en `sast_dast.md`.

## En proceso o pendiente de evidencia

- Infraestructura AWS: plantilla subida y parámetros preparados en la consola, pendiente de confirmación específica de los roles IAM; aún no se acredita despliegue funcional.
- ZAP sobre URL desplegada, prueba real de throttling y capturas AWS: pendientes del despliegue.
- Snapshot manual y recuperación: pendientes; la ampliación cada siete horas solo está propuesta.

No se declara la evaluación terminada mientras falten evidencias reales de AWS y DAST.
