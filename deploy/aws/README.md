# Despliegue AWS EVA 4

La plantilla define dos EC2, RDS privado, S3 privado, CloudFront, HTTP API, VPC Link/NLB privado, Secrets Manager, SSM y una alarma CloudWatch con SNS. No modifica la instancia de la evaluación anterior. Generar el JSON no crea servicios.

## Preparar y revisar

```sh
python deploy/aws/generate_template.py
cfn-lint deploy/aws/cloudformation.json
```

En CloudFormation, crear una pila nueva `dulce-arte-eva4`. Subir `cloudformation.json`. Revisar costo, cuenta, región y permisos. Esta plantilla crea roles IAM limitados: el frontend usa SSM; el backend utiliza los secretos y el prefijo S3 del proyecto. No necesita SSH ni un par de claves nuevo.

| Parámetro | Valor |
| --- | --- |
| UbuntuAmi | Mantener el parámetro público SSM de Canonical, Ubuntu 24.04 amd64 |
| CloudFrontPrefixList | ID regional de `com.amazonaws.global.cloudfront.origin-facing` |
| SourceRepository | Repositorio público de esta EVA |
| SourceRef | SHA de 40 caracteres del commit final revisado |
| BootstrapDatabase | `true` durante la primera inicialización; `false` después |

La lista CloudFront puede consultarse en VPC → Managed prefix lists. Su peso es 55 reglas de Security Group; comprobar cuota disponible. RDS selecciona una versión PostgreSQL disponible y su grupo compatible. El cliente Django exige TLS con verificación del servidor.

## Terminar la aplicación

Cuando la pila esté `CREATE_COMPLETE`, consultar Outputs. Las EC2 necesitan además terminar cloud-init, instalar dependencias y clonarse al commit indicado. Que CloudFormation termine no demuestra que la aplicación esté lista.

En la EC2 backend, mediante Systems Manager Run Command y el documento AWS-RunShellScript, ejecutar el configurador con el valor **FrontendUrl de esa misma pila**:

```sh
cd /srv/dulce_arte
sudo .venv/bin/python deploy/aws/configure_backend.py https://DOMINIO_DE_OUTPUTS.cloudfront.net
```

El configurador migra PostgreSQL con el rol dedicado, carga recetas e insumos de ejemplo, sube estáticos a S3 y activa Gunicorn. No crea contraseñas públicas. Crear la cuenta del equipo por un canal administrativo autorizado y seguro. No usar un password de demostración fijo en el despliegue.

Actualizar la pila manteniendo parámetros y poniendo **BootstrapDatabase=false** una vez creado el rol DB. Esto retira el acceso del perfil EC2 a la credencial maestra RDS. Verificar que el backend sigue funcionando con `dulce_app`.

## Verificar y documentar

1. Abrir FrontendUrl y comprobar login y catálogo; consultar `/api/health/`.
2. Realizar CRUD de un insumo temporal y mostrar `/api/evidencia/persistencia/` con una cuenta del equipo.
3. Ejecutar `python scripts/probar_rate_limit.py URL_API_GATEWAY/api/health/` y guardar 200/429.
4. Verificar RDS cifrado, privado, SG 5432 solo backend y retención de siete días.
5. Crear un snapshot manual de esa base y registrar su estado available; si el laboratorio lo impide, registrar el error verificable.
6. Verificar un recurso S3 desde CloudFront y que el acceso anónimo directo al bucket no funciona.
7. Revisar alarma CPU >80% durante dos períodos de cinco minutos. SNS necesita suscripción confirmada para entregar notificaciones.
8. Configurar la variable GitHub `DAST_AUTHORIZED_URL` con FrontendUrl y ejecutar el workflow SonarQube y ZAP con esa URL.
9. Exportar configuraciones con `scripts/collect_aws_evidence.py`; revisar el material antes de publicarlo.

## Restricciones y operación

AWS Academy puede bloquear creación de roles, Secrets Manager, CloudFront o balanceadores. No ampliar políticas del laboratorio para eludirlo. Registrar la restricción y adaptar usando LabRole/LabInstanceProfile o solicitar aprobación docente para un equivalente. La plantilla estándar requiere permiso para crear sus recursos y no se presenta como compatible con todo laboratorio sin probarla.

No se habilita la ampliación de snapshots cada siete horas por defecto. `backup_7h_lambda.py` muestra el manejador; requiere Scheduler `rate(7 hours)`, IAM limitado y una retención definida. Las copias automáticas de RDS siguen siendo un mecanismo distinto.

Antes de retirar el entorno, decidir qué datos y snapshots conservar. Apagar EC2 no detiene cargos de todos los demás servicios. RDS tiene política de snapshot al retirar la pila y S3 se conserva; ambos pueden seguir consumiendo crédito. No borrar evidencias ni datos sin revisar la recuperación.
