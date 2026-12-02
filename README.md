# Dulce Arte - Evaluación 4

Proyecto académico de Desarrollo Backend, evaluación 4, 2026.

Continuación independiente de [`dulce_arte_backend`](https://github.com/AmandaAZ04/dulce_arte_backend), tomado del commit `aaa27151d02a82274318a08cf74b75c4587cabe4`. Conserva vitrina, cotizaciones, cocina, inventario, Webpay de integración y retiros con QR. El repositorio anterior permanece separado.

## Cambios de la EVA 4

- Autenticación JWT con Simple JWT: Bearer para clientes HTTP y cookies HttpOnly para la web; CSRF en operaciones autenticadas por cookie.
- Tokens de acceso de cinco minutos, renovación con rotación y lista de revocación.
- Frontend exportable a HTML/JS/CSS para una EC2 diferente del backend.
- RDS PostgreSQL con TLS `verify-full`; contraseñas protegidas con PBKDF2 de Django.
- Configuración para estáticos S3 privados, documentación OpenAPI y Swagger protegido.
- Pruebas de permisos, CRUD, renovación, hashing y protección del origen.
- Scripts y documentación de despliegue, rate limit, SAST, DAST y evidencias.

## Ejecución local

Python 3.12, PostgreSQL 16 o superior. Crear un entorno virtual e instalar:

```sh
python -m pip install -r requirements-eva4.txt
```

Copiar `.env.example` a `.env` y configurar secretos y PostgreSQL local. Para producción usar los campos de `.env.eva4.example`; no subir `.env` a GitHub.

```sh
python manage.py migrate
python manage.py cargar_demo
python manage.py createsuperuser
python manage.py runserver
```

Durante desarrollo local Django puede servir la interfaz existente. El despliegue distribuido sirve `frontend/dist` desde otra EC2 y dirige `/api/*` a API Gateway.

```sh
python scripts/build_frontend.py
python manage.py test api --verbosity 2
python manage.py evidencia_hash
```

Las pruebas de concurrencia requieren PostgreSQL. `dulce_arte.test_settings` permite ejecutar `api.test_eva4` con SQLite como verificación rápida; no acredita RDS.

## API

| Ruta | Uso |
| --- | --- |
| `GET/POST /api/cuenta/` | Consultar sesión JWT, login, registro y logout web con CSRF |
| `POST /api/auth/refresh/` | Renovar cookies JWT con CSRF |
| `POST /api/token/` | Obtener access/refresh con username y password para pruebas HTTP |
| `POST /api/token/refresh/` | Renovar un refresh Bearer |
| `/api/recetas/` | Catálogo y CRUD autorizado para el equipo |
| `/api/insumos/` | CRUD del equipo; stock se ajusta mediante una operación auditable |
| `/api/pedidos/` | Pedidos propios del cliente; el equipo gestiona todos |
| `/api/movimientos/` | Historial de movimientos, solo equipo |
| `GET /api/evidencia/persistencia/` | Motor, conteos y TLS real, solo equipo |
| `/api/docs/` | Swagger, solo equipo |
| `GET /api/health/` | Comprobación mínima del servicio |
| `GET /api/health` | Comprobación con límite específico para demostrar throttling |

Entidades relacionadas: usuario, receta, insumo, ingrediente de receta, pedido, material de pedido, historial, movimiento y pago. Insumos y recetas admiten GET/POST/PUT/PATCH/DELETE; pedidos y movimientos conservan las restricciones del negocio.

## Despliegue verificado

La aplicación se desplegó y se comprobaron sus flujos principales. La versión final aprobó 54 pruebas PostgreSQL y 24 comprobaciones contra el entorno real. Los datos de acceso y la información detallada de infraestructura se entregan privadamente a la autora.

## Respaldos del panel

En Soy del equipo → Respaldos se pueden crear, descargar, importar y restaurar copias cifradas de datos del negocio. Crear, importar y restaurar requieren la contraseña actual del administrador; restaurar exige confirmación y conserva una copia previa. Las cuentas y sus claves permanecen intactas.

Consultar [la guía de respaldos](docs/respaldos.md) para el alcance, los clientes PostgreSQL requeridos y su diferencia respecto de los respaldos automáticos completos de RDS. La recuperación se verificó en la base temporal de pruebas; la creación, descarga e importación se comprobaron contra el despliegue.

## Estado y evidencias

Consultar `docs/estado.md` y `evidencias/README.md`. Una plantilla de infraestructura o un workflow preparado no equivale a un despliegue ni a un análisis ejecutado. Los resultados verificables se incorporan a medida que se realizan las pruebas.
