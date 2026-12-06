# Roadmap y criterios de aceptación

Las fases son secuenciales cuando una depende de permisos, datos o cambios de host de la anterior. Ninguna integración listada aquí se considera implementada hoy.

## Fase 0 — Base de arquitectura y gobierno

**Estado:** preparada en esta entrega documental.

- `AGENTS.md`, README, investigación upstream, decisiones, riesgos, skills y roadmap están versionados.
- Se conserva la licencia MIT existente.
- No se ha instalado Hermes, añadido dependencia, conectado cuenta o descargado modelo.

## Fase 1 — Prueba de confinamiento y pin reproducible de Hermes

**Objetivo:** desbloquear o rechazar el diseño de producción antes de tocar datos personales.

Aceptación:

1. Identificar un método de instalación reproducible de una versión exacta de Hermes, con commit/tag y hashes, sin usar `latest` ni parchear core.
2. Ejecutar Hermes sin herramientas de shell, código, escritura de archivos, delegación, instalación/gestión autónoma de extensiones o fallback a nube.
3. En una VM Mint/Ubuntu AMD64, demostrar límites del servicio nativo con usuario dedicado, confinamiento probado, red permitida, rutas permitidas y límites de systemd (o documentar con evidencia que la alternativa disponible es insuficiente).
4. Probar que correo o página hostil no puede acceder a comandos, rutas no autorizadas, secretos ni red arbitraria.
5. Si Hermes no puede operar con la frontera nativa admisible, detener el avance de conectores y presentar opciones de arquitectura. No compensarlo con un prompt.
6. Documentar la configuración exacta y reproducir el mismo bootstrap compartido en Ubuntu ARM64 dev y AMD64.

## Fase 2 — Esqueleto y runtime local

Aceptación:

- Instalar/arrancar Hermes y ZAUR bajo Linux nativo con versión fijada; sin integrar cuentas personales.
- Ollama local configurado con endpoint explícito. Desconectar Ollama produce error visible; no hay petición de IA a la nube.
- Configuración y datos viven fuera del repo; logs redactan secretos.
- Sistema inicia/para por systemd y arranca tras reboot sin sesión gráfica.
- Pruebas sintéticas verifican usuario, rutas, red, toolsets y ausencia de herramientas prohibidas.
- Ubuntu 24.04 ARM64 en Docker dev comparte scripts de preparación comunes, con pruebas específicas del host separadas.

## Fase 3 — Operación y canales de control

Aceptación:

- Evaluar Hermes Webapp para chat/estado y documentar las funciones administrativas faltantes antes de implementar interfaz ZAUR.
- Integrar Telegram, y después Slack si la autenticación y el modelo de permisos cumplen.
- Allowlists probadas para controladores; usuario no autorizado no puede leer estado privado, cambiar configuración ni confirmar acciones.
- Servicios enlazados a loopback por defecto; no se requieren puertos públicos para Telegram/Slack si los adaptadores operan de forma saliente.
- WhatsApp permanece fuera hasta acreditar ruta oficial, permitida y gratuita.

## Fase 4 — Correo de solo lectura

Aceptación:

- Gmail y Outlook permiten listar, buscar y leer dentro de scopes mínimos; no hay endpoint ni botón de enviar, editar, borrar, archivar o marcar leído.
- Adjuntos PDF/Word e imágenes se procesan con límites de tipo/tamaño, aislamiento y extracción local; el modelo permanece local.
- OAuth se autoriza de forma manual, cache cifrado/restringido y revocación documentada.
- Datos maliciosos de cuerpo/adjunto no amplían herramientas ni rutas; pruebas de inyección pasan con datos sintéticos.
- Confirmar restricciones de Google OAuth y continuidad de refresh token para una cuenta personal.

## Fase 5 — Calendario, tareas y resúmenes

Aceptación:

- Outlook Calendar y calendarios iCloud consultan eventos; conflictos y horas libres comparados con zona horaria y recurrencias probadas.
- Crear/modificar eventos Apple/iCloud solo tras confirmación explícita de los detalles y del calendario destino.
- Outlook Calendar continúa read-only. No hay escritura de tareas/email por inferencia autónoma.
- Resúmenes configurables por operador/usuario en horario, días, contenido, frecuencia y canal; trabajos no ejecutan scripts arbitrarios enviados por el modelo.
- Backup/restore conserva calendario/configuración requerida sin filtrar tokens a logs o Git.

## Fase 6 — Investigación y navegación

Aceptación:

- Elegir fuente(s) de búsqueda tras revisar coste, privacidad, términos, claves y límite de tasa; excluir proveedores de IA remotos.
- Extracción web y navegador en entorno confinado, sin acceso a archivos del usuario ni redes internas.
- Investigación académica, mercado y seguimiento de precios citan URLs/fechas y distinguen hechos de inferencias.
- Monitorización tiene cuota, pausas, reglas de dominio y límites de frecuencia.
- La navegación hostil no puede cambiar configuración, instalar plugins ni ejecutar comandos.

## Fase 7 — Archivos, educación, GitHub y domótica

Aceptar cada conector por separado:

- Archivos: raíces autorizadas, operaciones limitadas, symlinks/rutas maliciosas cubiertos por pruebas.
- Plataformas educativas: solo consultas cuyo acceso y condiciones estén permitidos; no automatizar entregas.
- GitHub: lectura de PR, fechas y estado de checks; sin revisión de código ni escrituras.
- Home Assistant: solo después de reducir API/token y lista de servicios/dispositivos; toda acción de control con autorización explícita.
- Teams, iMessage o cualquier canal opcional requiere condiciones de infraestructura y revisión de exposición antes de aceptarse.

## Fase 8 — Instalación general y operación mantenible

Aceptación:

- Desde Mint limpio compatible, `git clone …; cd zaur; ./install.sh` realiza preparación idempotente y muestra cambios previos.
- `update`, `uninstall`, `backup` y `restore` tienen modos de comprobación, logs redactados y manejo de errores; backup cifrado y restauración probada.
- Pruebas de instalación limpia, actualización desde versión anterior, rollback, reinstalación y desinstalación preservando datos por defecto.
- CI cubre AMD64/ARM64 para código común y VM Mint/AMD64 para release.
- Se publica inventario de componentes, licencias, hashes y procedimiento de actualización/advisory.
