# Análisis de seguridad: resultados y tratamiento

## SAST ejecutado

El análisis real de SonarQube sobre el commit `d5b8847e7d8236966c29a065984b40c12844662a` terminó el 30 de noviembre de 2026. Ejecución: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46535452668 . El artefacto `sonarqube-resultados` contiene el JSON exportado del servidor efímero. El resumen conservado en `evidencias/sonarqube_inicial.json` procede del log de esa misma ejecución.

Se registraron **7 observaciones** y Quality Gate `OK`. Ese resultado del gate no equivale a ausencia de problemas: la lista exportada contiene una observación CRITICAL. La consulta de hotspots falló por usar un parámetro incompatible y quedó identificada como no disponible, nunca como cero hotspots; el parámetro se corrigió para la ejecución posterior.

| Regla | Ubicación inicial | Resultado | Tratamiento |
| --- | --- | --- | --- |
| python:S3752 | `api/web_views.py`, seis páginas | MINOR: métodos HTTP sin declarar | Se añadió `require_safe` para GET/HEAD; una prueba comprueba que POST recibe 405. Verificar la nueva ejecución. |
| python:S4502 | `api/payment_views.py`, retorno de Webpay | CRITICAL: revisar desactivación de CSRF | Excepción limitada y revisada, mantenida para el POST externo de Webpay. No se oculta ni se marca automáticamente como resuelta. |

### Revisión de S4502

El retorno recibe un token de Transbank, no la autorización de una sesión del navegador. `confirmar_pago` exige que el token exista, consulta `commit` al proveedor y compara estado AUTHORIZED, código cero, orden, sesión e importe antes de marcar el pedido pagado. El retorno sin token válido no crea ni confirma pagos. La anulación también exige la pareja orden/token existente. Las operaciones de iniciar y verificar pago mantienen autenticación JWT; las escrituras por cookie exigen CSRF.

Se mantiene `csrf_exempt` únicamente en este callback, con explicación en el código. No se justifica aplicar la misma excepción al login, registro, inventario o pedidos. Riesgo residual: el token de retorno es sensible y debe protegerse con HTTPS, evitarse en logs y no divulgarse. Webpay está en ambiente de integración y nunca se presenta como cobro real.

Las pruebas cubren un retorno autorizado y el rechazo de un token desconocido sin consultar el gateway. La revisión debe ampliarse si cambia el contrato del proveedor, se usa Webpay productivo o se modifica la validación del importe.

### Verificación posterior de SAST

La ejecución https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46536165837 analizó el commit `6fb06bec62210a64f4ca114c4bdd9cdb378b711e`: **1 observación, 0 hotspots y Quality Gate OK**. Las seis observaciones S3752 desaparecieron. S4502 permanece visible en el retorno de Webpay, con la revisión anterior; no se declara eliminado el riesgo solo porque el gate aprobó. Resumen: `evidencias/sonarqube_revision.json`. Las 44 pruebas de ese commit aprobaron: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46536165958 .

## DAST

**Pendiente de despliegue funcional.** No se ha ejecutado ZAP contra una URL ajena ni se inventan resultados. El workflow exige que la URL HTTPS coincida con la variable `DAST_AUTHORIZED_URL` de este repositorio.

Cuando exista el despliegue, ejecutar el workflow `SonarQube y ZAP` con `target=FrontendUrl`. Conservar el artefacto `zap-resultados`, fecha, URL, commit y código de salida; clasificar cada alerta del HTML/JSON indicando impacto, corrección o justificación y volver a probar lo corregido. Los avisos de ZAP no se convierten automáticamente en vulnerabilidades confirmadas.

ZAP Baseline explora y analiza pasivamente las respuestas, sin sesión del equipo. No acredita toda la autorización ni todos los flujos autenticados. Complementar con CRUD, permisos, CSRF y evidencia de persistencia real en RDS.
