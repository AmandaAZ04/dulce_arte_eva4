# Informe técnico - Dulce Arte, EVA 4

Amanda Angélica Álvarez Álvarez · IEC-N4-C1 · 2026.

## 1. Objetivo y alcance

Dulce Arte gestiona una pastelería con retiro presencial: catálogo, pedidos personalizados, cotizaciones, cocina, reservas de insumos, inventario y confirmación de retiro mediante QR. Se reutiliza el dominio de la evaluación anterior y se incorpora una arquitectura distribuida para la Unidad 3. Webpay permanece en integración; no realiza cobros reales.

El estado verificable de cada requisito está en `estado.md`. Este informe distingue implementación en código, pruebas ejecutadas e infraestructura efectivamente desplegada. La plantilla por sí sola no acredita servicios funcionando.

## 2. Arquitectura preparada

```mermaid
flowchart TD
    U["Navegador"] --> C["CloudFront HTTPS"]
    C --> F["EC2 frontend: HTML"]
    C --> S["S3 privado: CSS, JS, imágenes"]
    C --> G["API Gateway HTTP API"]
    G --> V["VPC Link y NLB privado"]
    V --> B["EC2 backend: Django REST"]
    B --> R["RDS PostgreSQL con TLS"]
    B --> M["CloudWatch y alarma"]
```

CloudFront ofrece un único origen HTTPS al navegador y dirige `/api/*` a API Gateway, `/static/*` a S3 y el resto a la EC2 del frontend. Así se conserva una sola procedencia para cookies y CSRF y se evita almacenar tokens en localStorage. El frontend se genera con `scripts/build_frontend.py`; sus seis páginas se sirven desde una EC2 distinta de Django.

Se elige HTTP API por su integración HTTP y limitación por ruta. REST API sería apropiada si se necesitasen API keys con planes de uso u otras funciones específicas; una API key no sustituye JWT ni permisos de usuario. El NLB y VPC Link permiten que el backend reciba únicamente tráfico por una integración privada. Son componentes adicionales a los mínimos de la pauta, con costo y disponibilidad que deben revisarse en el laboratorio.

| Tramo | Protección prevista |
| --- | --- |
| Navegador → CloudFront | HTTPS |
| CloudFront → API Gateway | HTTPS |
| API Gateway → backend por NLB privado | Red privada y Security Groups; el tramo usa HTTP |
| Django → RDS | TLS con `sslmode=verify-full` y CA de AWS |
| CloudFront → S3 | OAC, firma SigV4 y HTTPS |
| CloudFront → EC2 frontend | HTTP para páginas públicas, con SG restringido a la lista de CloudFront |

No se declara cifrado de extremo a extremo: existen los tramos HTTP indicados. Para eliminar ese límite se necesita un certificado válido y una integración TLS para el origen correspondiente. Las contraseñas y JWT no pasan por la EC2 frontend: `/api/*` va directamente al origen API Gateway.

## 3. Modelo y API

Las entidades incluyen usuario, receta, insumo, ingrediente de receta, pedido, material de pedido, historial, movimiento y pago. Las claves foráneas, restricciones y transacciones conservan las relaciones. MaterialPedido copia los ingredientes de un pedido para que una edición posterior de la receta no altere su reserva histórica.

Recetas e insumos admiten GET, POST, PUT, PATCH y DELETE. Las recetas se desactivan al eliminarlas para conservar referencias históricas. El stock solo cambia mediante operaciones de ajuste auditables; no se permite editar stock o reservado directamente desde su serializer. Los movimientos permanecen de solo lectura y los pedidos avanzan mediante acciones de negocio autorizadas.

Las validaciones usan serializers, validadores de Django y restricciones PostgreSQL. Se emplean respuestas 200/201/204, 400 para datos inválidos, 401 al faltar JWT válido, 403 para falta de permisos y 404 cuando un pedido pertenece a otra persona. El endpoint `/api/evidencia/persistencia/`, exclusivo del equipo, consulta el motor real, conteos y estado TLS mediante `pg_stat_ssl`.

La operación de defensa sugerida es crear un insumo vacío desde La despensa, editar su mínimo, comprobarlo por la API y eliminar el registro temporal. Es una demostración de persistencia sin cambiar stock de pedidos existentes.

## 4. Identidad y permisos

Se utiliza Simple JWT. El access token dura cinco minutos y el refresh ocho horas. La rotación genera un refresh nuevo y revoca el anterior en la lista de revocación. El cierre de sesión elimina las cookies y revoca el refresh. Un access token sustraído puede seguir siendo válido hasta su vencimiento; la expiración corta reduce ese intervalo. Los permisos siempre consultan al usuario real del servidor.

La web recibe JWT en cookies HttpOnly, Secure en AWS y SameSite=Lax. Se exige CSRF en login, registro, renovación y escrituras autenticadas por cookie. La API también acepta Authorization: Bearer para pruebas HTTP. La cabecera `X-Dulce-Rol` solo selecciona la cookie de cliente o equipo; no concede privilegios. El alta pública nunca asigna is_staff, aunque el cliente intente enviarlo.

El desarrollo local mantiene sesiones Django para las páginas renderizadas y el administrador; esas sesiones no sustituyen la autenticación JWT de la API. El despliegue separado sirve páginas estáticas en el frontend. Contraseñas, secretos JWT y credenciales de base se mantienen fuera del repositorio.

## 5. Hash y criptografía

Hash transforma datos en un resumen de longitud definida. Para seguridad se busca resistencia a preimagen, segunda preimagen y colisiones. Hash no tiene una clave para recuperar el original. El cifrado es reversible para quien posee la clave; la codificación, como Base64, solo cambia la representación y no protege un secreto.

MD5 tiene colisiones prácticas y es demasiado rápido para almacenar contraseñas. SHA-1 también tiene colisiones conocidas. SHA-2 incluye SHA-256 y SHA-512; SHA-3 utiliza una construcción distinta. Un SHA rápido por sí solo sigue siendo insuficiente para contraseñas: facilita probar grandes cantidades de candidatos.

Django usa PBKDF2-SHA256 mediante `set_password`, `make_password` y `check_password`. Añade un salt aleatorio y un costo de iteraciones. El salt se almacena junto al hash, no es una clave secreta y evita que contraseñas iguales tengan el mismo resultado. Argon2 es otra opción especializada con costo de memoria; este proyecto conserva PBKDF2 del framework por compatibilidad y verificación reproducible.

`python manage.py evidencia_hash` demuestra algoritmo, salts diferentes y verificación correcta con una contraseña efímera. No divulga el password ni hashes de personas reales.

## 6. Red, RDS y S3

RDS se define sin exposición pública, en dos subredes privadas y con 5432 permitido únicamente desde el Security Group del backend. Se solicita cifrado en reposo desde la creación y siete días de respaldos. El cliente Django exige TLS y verifica tanto la CA como el hostname de RDS; el estado del servidor debe comprobarse en la instancia desplegada. El bootstrap crea un rol `dulce_app` para la aplicación; la credencial maestra no se guarda en el archivo de ejecución. Después del bootstrap se retira su permiso de lectura en Secrets Manager.

El bucket tiene SSE-S3 AES256, versionado y las cuatro opciones de Block Public Access. CloudFront accede a los objetos con OAC y una política que limita la distribución autorizada. La política deniega HTTP. El rol del backend puede gestionar únicamente los objetos bajo `static/*`; el frontend tiene un rol separado sin acceso a secretos.

Cifrado protege los datos almacenados, IAM decide quién accede y versionado conserva versiones; son controles diferentes. Para archivos privados puntuales se pueden generar URL prefirmadas con duración corta. Quien posee una URL prefirmada puede usarla mientras sea válida; no se debe registrar ni publicar esa URL como si fuera un enlace público permanente.

## 7. API Gateway y throttling

La plantilla establece 20 solicitudes por segundo y ráfaga 40 como objetivo general. La ruta de prueba `GET /api/health/` tiene 2 por segundo y ráfaga 5. `scripts/probar_rate_limit.py` envía 40 solicitudes acotadas a esa ruta de la URL execute-api y guarda códigos y tiempos. Debe observar respuestas 200 y 429. No se exige que cada umbral produzca exactamente un rechazo: AWS aplica throttling como objetivo best-effort.

Autenticación identifica; autorización permite una operación sobre un recurso; throttling controla frecuencia. Protección DDoS aborda ataques de disponibilidad más amplios. AWS Shield Standard aporta protección de infraestructura y AWS WAF filtra solicitudes HTTP mediante reglas; no se afirma que WAF o Shield Advanced estén desplegados. Una limitación de solicitudes no sustituye esas capas.

## 8. Monitoreo, respaldo y recuperación

CloudWatch registra métricas como CPUUtilization, NetworkIn/Out y StatusCheckFailed. Un log registra eventos; una métrica representa una serie numérica; una alarma evalúa una condición en una ventana. La plantilla define CPU promedio superior a 80% durante dos períodos de cinco minutos y un topic SNS. No es necesario provocar una falla. La entrega de notificaciones requiere una suscripción confirmada.

RDS conserva respaldos automáticos durante siete días y permite recuperación puntual dentro de su ventana disponible. Un snapshot manual representa un punto concreto y permanece hasta su eliminación. Restaurar crea otra instancia; se debe revisar el punto recuperado, SG, TLS, credenciales y endpoint antes de cambiar la aplicación. Crear un snapshot no demuestra por sí solo una restauración exitosa.

RDS no ofrece una opción nativa de backups cada siete horas. Como ampliación, EventBridge Scheduler con `rate(7 hours)` puede invocar `backup_7h_lambda.py` para solicitar snapshots. Requiere IAM limitado y retención explícita para evitar acumulación. Esa ampliación no se necesita para el puntaje completo según la pauta y no se considera implementada solo por incluir el archivo.

## 9. SAST, DAST y límites

SonarQube analiza estáticamente `api` y `dulce_arte`. El workflow instala un servidor efímero oficial y exporta resultados reales. ZAP Baseline explora el despliegue y analiza pasivamente respuestas HTTP. El job DAST solo acepta la URL propia configurada en `DAST_AUTHORIZED_URL`.

| Aspecto | SAST / SonarQube | DAST / ZAP Baseline |
| --- | --- | --- |
| Entrada | Código fuente | Aplicación ejecutándose |
| Detecta | Reglas inseguras, errores y mantenibilidad | Cabeceras, cookies y otros problemas observables |
| Puede revisar código sin despliegue | Sí | No |
| Limitación principal | Falsos positivos y desconocimiento del entorno real | Cobertura de rutas y usuarios; el baseline no prueba toda la lógica de autorización |

Los hallazgos y su tratamiento se completan en `sast_dast.md` con el identificador real de ejecución. Una prueba sin sesión no acredita que se hayan recorrido las pantallas del equipo ni todas las operaciones autenticadas.

## 10. Recomendaciones de IA contrastadas

Se documentan en `uso_ia.md`. Se validaron las recomendaciones sobre rotación JWT y sobre distribución de S3 privado con documentación oficial. La evidencia de aplicación está en configuración, pruebas y plantilla; la evidencia de funcionamiento de AWS requiere el despliegue real.

## Fuentes técnicas

- Django passwords: https://docs.djangoproject.com/en/5.2/topics/auth/passwords/
- Django CSRF: https://docs.djangoproject.com/en/5.2/ref/csrf/
- Simple JWT: https://django-rest-framework-simplejwt.readthedocs.io/en/stable/settings.html
- HTTP API throttling: https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html
- RDS TLS: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html
- S3 con OAC: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html
- ZAP Baseline: https://www.zaproxy.org/docs/docker/baseline-scan/
