# Análisis de seguridad: resultados y tratamiento

## SAST ejecutado

El análisis real de SonarQube sobre el commit `d5b8847e7d8236966c29a065984b40c12844662a` terminó el 30 de noviembre de 2026. Ejecución: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46535452668 . El artefacto `sonarqube-resultados` contiene el JSON exportado del servidor efímero. El resumen conservado en `evidencias/sonarqube_inicial.json` procede del log de esa misma ejecución.

Se registraron **7 observaciones** y Quality Gate `OK`. Ese resultado del gate no equivale a ausencia de problemas: la lista exportada contiene una observación CRITICAL. La consulta de hotspots falló por usar un parámetro incompatible y quedó identificada como no disponible, nunca como cero hotspots; el parámetro se corrigió para la ejecución posterior.

| Regla | Ubicación inicial | Resultado | Tratamiento |
| --- | --- | --- | --- |
| python:S3752 | `api/web_views.py`, seis páginas | MINOR: métodos HTTP sin declarar | Se añadió `require_safe` para GET/HEAD; una prueba comprueba que POST recibe 405. Corregido y verificado en ejecuciones posteriores. |
| python:S4502 | `api/payment_views.py`, retorno de Webpay | CRITICAL: revisar desactivación de CSRF | Excepción limitada y revisada, mantenida para el POST externo de Webpay. No se oculta ni se marca automáticamente como resuelta. |

### Revisión de S4502

El retorno recibe un token de Transbank, no la autorización de una sesión del navegador. `confirmar_pago` exige que el token exista, consulta `commit` al proveedor y compara estado AUTHORIZED, código cero, orden, sesión e importe antes de marcar el pedido pagado. El retorno sin token válido no crea ni confirma pagos. La anulación también exige la pareja orden/token existente. Las operaciones de iniciar y verificar pago mantienen autenticación JWT; las escrituras por cookie exigen CSRF.

Se mantiene `csrf_exempt` únicamente en este callback, con explicación en el código. No se justifica aplicar la misma excepción al login, registro, inventario o pedidos. Riesgo residual: el token de retorno es sensible y debe protegerse con HTTPS, evitarse en logs y no divulgarse. Webpay está en ambiente de integración y nunca se presenta como cobro real.

Las pruebas cubren un retorno autorizado y el rechazo de un token desconocido sin consultar el gateway. La revisión debe ampliarse si cambia el contrato del proveedor, se usa Webpay productivo o se modifica la validación del importe.

### Verificación posterior de SAST

La ejecución https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46536165837 analizó el commit `6fb06bec62210a64f4ca114c4bdd9cdb378b711e`: **1 observación, 0 hotspots y Quality Gate OK**. Las seis observaciones S3752 desaparecieron. S4502 permanece visible en el retorno de Webpay, con la revisión anterior; no se declara eliminado el riesgo solo porque el gate aprobó. Resumen: `evidencias/sonarqube_revision.json`. Las 44 pruebas de ese commit aprobaron: https://github.com/AmandaAZ04/dulce_arte_eva4/actions/runs/46536165958 .

## DAST ejecutado y verificado

ZAP Baseline se ejecutó dos veces el 1 de diciembre de 2026 contra el despliegue propio, con alcance autorizado y sin sesión del equipo. La primera pasada registró 58 reglas aprobadas, cero FAIL y diez avisos. Después de corregir el formulario y las cabeceras, la segunda registró **61 reglas aprobadas, cero FAIL y siete avisos**, sobre 19 URL. Un workflow aprobado no significa que todos los avisos hayan desaparecido.

Se corrigió el formulario de acceso para usar POST y un destino API explícito, evitando enviar contraseñas en la URL cuando JavaScript no interviene. Se añadió `no-store` al HTML y una política de cabeceras en la distribución para aplicar también HSTS, nosniff, DENY, Referrer-Policy y Permissions-Policy a los estáticos. La cabecera del servidor de origen se sustituyó por una identificación sin versión.

| Aviso restante | Evaluación y tratamiento |
| --- | --- |
| 10015: revisar Cache-Control | HTML comprobado con no-store; revisar directivas adicionales según los navegadores objetivo. |
| 10038: CSP ausente | Pendiente de endurecer en la página HTML de error 403 de la API. No contiene información privada. |
| 10049: Non-Storable Content | Resultado esperado de no-store; se evita conservar páginas en la caché del navegador. |
| 10055: style-src unsafe-inline | Riesgo residual: la interfaz actual utiliza estilos en línea. script-src permanece limitado a self. Extraer estilos permitiría endurecerlo. |
| 10111: autenticación identificada | Identifica el punto de login; no demuestra eludir la autenticación. |
| 10202: token CSRF no encontrado en HTML estático | El cliente obtiene CSRF con JavaScript. Las comprobaciones reales verificaron rechazo 403 sin token y login 200 con token y credenciales válidas. |
| 90004: COEP ausente | No se habilitó aislamiento cross-origin; queda como endurecimiento pendiente, sin afirmar ausencia de riesgo. |

Las pruebas autenticadas complementarias verificaron 24 comprobaciones sobre el entorno real, incluidos permisos, renovación JWT, inventario, cookies y TLS. Los usuarios de verificación quedaron desactivados y la receta de prueba se retiró mediante borrado lógico, conservando el historial.

Los informes técnicos detallados y sus referencias se entregan privadamente a la autora. No se publican identificadores ni direcciones del entorno en este documento.

La ejecución final de SonarQube mantuvo **una observación S4502, cero hotspots y Quality Gate OK**, con la justificación Webpay descrita arriba.
