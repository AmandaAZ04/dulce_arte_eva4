# Defensa individual de cinco minutos

## 0:00-1:00 - Demostración

«Este es Dulce Arte, un sistema para una pastelería con retiro presencial. El frontend se comunica con la API usando JSON y autenticación JWT. Entraré con una cuenta del equipo, crearé un insumo temporal y modificaré su mínimo. Voy a consultarlo desde la API para comprobar que el cambio se guardó en PostgreSQL. Finalmente eliminaré el registro temporal, que no tiene stock ni referencias.»

Mostrar la operación real y el endpoint de persistencia solo después de desplegar y verificar RDS. No atribuir al RDS una prueba que se ejecutó en PostgreSQL de CI.

## 1:00-2:30 - Arquitectura y seguridad

«El frontend y el backend están separados en dos EC2. API Gateway expone la API y aplica límites de solicitudes. RDS guarda datos con cifrado en reposo y una conexión TLS verificada; su puerto 5432 solo admite al backend. S3 almacena los recursos, bloquea el acceso público y los distribuye con CloudFront. Las contraseñas usan PBKDF2 con salt generado por Django y no se almacenan en texto plano.»

Abrir índice de evidencias, throttling 2/s y ráfaga 5, respuestas 429, SG de RDS, cifrado y política S3. Indicar cualquier componente que aún esté pendiente en vez de presentarlo como operativo.

## 2:30-3:00 - Seguridad y operación

Mostrar ejecución SonarQube, hallazgo y tratamiento; ZAP Baseline y su alcance; alarma CloudWatch y retención de backups. Un análisis con alertas requiere explicar su impacto y decisión, no solo mostrar el número.

## 3:00-5:00 - Respuestas técnicas

| Pregunta | Respuesta vinculada al proyecto |
| --- | --- |
| ¿SAST y DAST? | SonarQube revisa código sin ejecutarlo. ZAP revisa respuestas del despliegue. Se complementan y tienen cobertura limitada. |
| ¿Hash, cifrado y Base64? | Hash no se revierte con una clave; cifrado sí; Base64 solo representa datos. JWT está firmado, no necesariamente cifrado. |
| ¿Por qué no MD5? | Es rápido y tiene colisiones prácticas; para contraseñas usamos una función especializada con costo y salt, PBKDF2 de Django. |
| ¿Qué hace el salt? | Es aleatorio por contraseña y se guarda con el hash; impide que dos contraseñas iguales produzcan el mismo resultado. |
| ¿SHA-1, SHA-2 y SHA-3? | SHA-1 tiene colisiones conocidas. SHA-2 incluye SHA-256/512. SHA-3 usa otra construcción. Un SHA simple no reemplaza un hasher de contraseñas. |
| ¿Qué protege JWT? | Demuestra identidad e integridad de sus claims; el backend sigue comprobando permisos. Un token firmado no oculta por sí solo su contenido. |
| ¿Qué sucede al cerrar sesión? | Se eliminan cookies y se revoca refresh; un access robado puede persistir hasta sus cinco minutos de validez. |
| ¿Throttling es anti-DDoS? | Controla frecuencia, pero no reemplaza Shield o WAF. La prueba de Gateway muestra 200 y 429; el límite es best-effort. |
| ¿Métricas, logs y alarmas? | Métricas son series numéricas, logs son eventos, alarmas evalúan condiciones. Usamos CPUUtilization para una alarma. |
| ¿Cómo recuperar? | Restaurar snapshot o punto dentro de la ventana de RDS crea una instancia nueva; verificar datos, TLS, SG y actualizar el endpoint. |
| ¿Cada siete horas? | Scheduler rate(7 hours) y Lambda podrían crear snapshots. Es una ampliación distinta de backups nativos y necesita retención. |
| ¿Qué queda por mejorar? | TLS en todos los saltos, CSP sin estilos inline, cobertura DAST autenticada, vigilancia operativa y retención de snapshots opcionales. |
