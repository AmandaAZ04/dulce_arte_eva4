# Estado verificable - 30 de noviembre de 2026

## Realizado

- Repositorio nuevo creado y código publicado, separado de la EVA anterior.
- JWT, permisos de equipo/cliente, cookies HttpOnly con CSRF y renovación implementados.
- Frontend exportable a seis páginas, conservando diseño y funciones originales.
- 41 pruebas ejecutadas y aprobadas con PostgreSQL en GitHub Actions.
- Comprobaciones Django, migraciones, JavaScript, exportación y cfn-lint aprobadas.
- Plantilla CloudFormation y bootstrap preparados para EC2, RDS, S3, Gateway y CloudWatch.

Validación aprobada: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46532390412
La ejecución posterior de validación también aprobó: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46532791083

## En proceso o pendiente de evidencia

- SonarQube: ejecución inicial detectó que se consultaba el servidor antes de terminar su arranque; se corrigió la espera y se inició una nueva ejecución. No se atribuyen hallazgos a una ejecución incompleta.
- Infraestructura AWS: preparada en código; aún no se acredita despliegue funcional.
- ZAP sobre URL desplegada, prueba real de throttling y capturas AWS: pendientes del despliegue.
- Snapshot manual y recuperación: pendientes; la ampliación cada siete horas solo está propuesta.

No se declara la evaluación terminada mientras falten evidencias reales de AWS y DAST.
