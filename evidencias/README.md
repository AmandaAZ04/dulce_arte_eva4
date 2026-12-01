# Índice de evidencias EVA 4

Entregar las evidencias numeradas y accesibles antes de la defensa. No publicar contraseñas, tokens, cookies ni URLs prefirmadas completas. Los archivos bajo `raw/` están excluidos de Git por defecto para revisión previa.

| ID | Evidencia | Comprobación requerida |
| --- | --- | --- |
| E01 | `validacion_ci.json` | Ejecución real, commit, 44 pruebas PostgreSQL y resultado |
| E02 | Frontend y API | Operación CRUD visible, JSON, código HTTP y consulta del registro |
| E03 | Dos EC2 | Instancias diferentes, frontend servido y API operativa |
| E04 | JWT y permisos | Login, cookie HttpOnly o Bearer oculto, recurso permitido y denegación a otro usuario |
| E05 | `sonarqube_inicial.json`, `sonarqube_revision.json` | Dos ejecuciones reales: siete observaciones iniciales, seis corregidas y excepción Webpay revisada; explicación en `docs/sast_dast.md` |
| E06 | ZAP | Informe HTML/JSON del despliegue propio y análisis de una alerta o ausencia de hallazgos |
| E07 | API Gateway | Integración, configuración 2/s y ráfaga 5, prueba real 200/429 |
| E08 | RDS | Motor, SG 5432, cifrado en reposo, consulta de persistencia y TLS |
| E09 | S3 | Objeto funcional, SSE, Block Public Access, política y distribución autorizada |
| E10 | CloudWatch | Métricas y alarma de CPU con umbral y ventana |
| E11 | Respaldos | Retención automática y snapshot manual o restricción demostrable del laboratorio |
| E12 | IA | `docs/uso_ia.md`, fuentes oficiales y decisiones |

`scripts/collect_aws_evidence.py` exporta configuraciones de la pila sin consultar valores de Secrets Manager. `scripts/probar_rate_limit.py` comprueba Gateway. Capturar configuración y resultado; una pantalla con el nombre del servicio no demuestra funcionamiento.

## Actualización del 1 de diciembre de 2026

Se verificaron el despliegue funcional, 24 comprobaciones autenticadas, el límite de solicitudes, el almacenamiento privado y los respaldos. El detalle se entrega privadamente a la autora para evitar publicar información del entorno. El tratamiento de los resultados de las dos pasadas de ZAP está en `docs/sast_dast.md`.

Las evidencias privadas no incluyen contraseñas, JWT ni valores de Secrets Manager. La cuenta administradora y su credencial se entregan por separado a su propietaria.
