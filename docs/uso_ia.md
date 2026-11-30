# Uso de IA y validación técnica

## Recomendación 1: JWT con expiración corta y refresh revocable

Solicitud de trabajo: adaptar la autenticación de Dulce Arte a JWT para cumplir la EVA 4 y conservar permisos separados para cliente y equipo.

Recomendación obtenida: usar Simple JWT, access de cinco minutos, rotación de refresh y blacklist; evitar guardar credenciales de sesión en localStorage. Las cookies HttpOnly necesitan CSRF para escrituras.

Validación: [configuración oficial Simple JWT](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/settings.html), [blacklist](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/blacklist_app.html) y [CSRF de Django](https://docs.djangoproject.com/en/5.2/ref/csrf/).

Aplicación: `api/authentication.py`, `api/auth_views.py`, `SIMPLE_JWT` y `api/test_eva4.py`. Se conservan autenticación Bearer para pruebas y cookies HttpOnly para la interfaz. El servidor comprueba is_staff; el rol elegido en pantalla no concede permisos. Límite: el access sustraído puede funcionar hasta su vencimiento, aunque se haya revocado el refresh.

## Recomendación 2: S3 privado con CloudFront OAC y RDS con TLS verificable

Solicitud de trabajo: separar almacenamiento y persistencia en AWS sin abrir el bucket completo ni publicar PostgreSQL.

Recomendación obtenida: bloquear acceso público en S3, usar OAC para recursos de interfaz, cifrar en reposo y restringir 5432 al backend. Verificar la CA y hostname de RDS en lugar de limitarse a solicitar cifrado sin validar el servidor.

Validación: [OAC oficial](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) y [TLS PostgreSQL en RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html).

Aplicación: plantilla CloudFormation, `DB_SSLMODE=verify-full`, `DB_SSLROOTCERT`, `AWS_STORAGE_BUCKET_NAME` y bootstrap con Secrets Manager. Se descarta publicar todo el bucket. El código preparado debe contrastarse con las configuraciones reales tras desplegar.

## Responsabilidad y verificación

La IA colaboró en implementación, documentación y diagnóstico de pruebas. Las decisiones se revisaron con documentación primaria. No se sustituyen ejecuciones de SonarQube, ZAP, AWS ni pruebas de persistencia por texto generado. El informe registra resultados observados y mantiene pendientes explícitos.
