# Roadmap y criterios de aceptación

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. Revisión de código actual: rama `Fase_1C-Inferencia_local_real`, HEAD `62a2bcd68f37a8b55aa488c05b83720769e3a263`, tree `985b50861cedc0d9602c6e6c9b0a87e9276ef693`, inicialmente limpio y sincronizado con `origin`. La verificación de procedencia en snapshot limpio de los paths `engine/` rastreados pasó: 28.323 blobs upstream, 78 exclusiones intencionales, 92 deltas declarados (9 adiciones/83 modificaciones), 44 normalizaciones CRLF, 28.332 archivos, 276.855.151 bytes y cero diferencias inesperadas. Snapshot SHA-256 `3be7d32d9eafbdc8748033f042c05b0672d9f1d377b9e84ea139acd2c8c0ae54`; `.zaur/dev-evidence/20261208T184929Z-vendor-verification-head-62a2/`. Las cuatro exclusiones Nix Desktop/Electron constan por path y motivo; Webapp source permanece. La firma upstream no se pudo verificar.

El último OSV-Scanner 2.7.1, sobre lockfiles/SBOM del snapshot de modificaciones que coincide byte por byte con el diff comprometido de HEAD, encontró 42 filas únicas por paquete/versión/advisory y 37 IDs canónicos: 26 altos y 11 moderados. Diez filas son el sentinel `hermes-agent==0.0.0`; sus rangos OSV terminan entre 0.11.0 y `last_affected=0.19.0`, antes del pin v0.23.6, por lo que no se cuentan como dependencias vulnerables atribuibles. Restan 27 advisories atribuibles (21 altos, 6 moderados); el escaneo termina exit 1. `cross-spawn` y `websocket-driver` se corrigieron en los locks revisados. Revisión de rutas confirma 22 advisories para `tar@7.5.24` y cinco para `glob`/`minimatch`, todos en lock PNPM de scopes de build/desarrollo, sin evidencia de inclusión en la imagen runtime. Los consumidores soportados no admiten una actualización a tar 8 sin cambio mayor incompatible; no se forzó. Inventario exacto de licencias: fuente 886 registros `UNKNOWN` (835 PURLs/828 tuplas únicas), imágenes AMD64 511 registros (217 PURLs), con JSON/CSV persistentes en `.zaur/dev-evidence/20261208T-license-unknown-inventory-review/`; la revisión legal continúa parcial.

SBOM: seis archivos SPDX de locks; snapshots separados de website instalado, venv Python de desarrollo y tres imágenes Docker AMD64. No representan la distribución final ni el runtime Python nativo instalado. CI hosted sigue pendiente; no hubo push.

| Criterio | Estado |
| --- | --- |
| Fuente, pin y delta Hermes | Pasado para correspondencia de contenido Git: `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`. Firma criptográfica no verificada (`git verify-tag`: no signature). |
| Rutas, modos, contenido y archivos ignorados | Pasado en snapshot limpio actual de los archivos rastreados, con 78 exclusiones y 92 deltas declarados; artefactos ignorados del checkout se preservaron y excluyeron. |
| Instalación sin clone upstream | Instalador experimental anterior usó `engine/` y locks fijados sin clonar Hermes ni construir UI; instalación desde estado actual no repetida. |
| Componentes y licencias | Parcial: Desktop/Electron y dependencias Nix node-gyp retirados; Webapp renderer se conserva. Fuentes, pruebas y SBOM de Photon retirados al no verificarse licencia de los tarballs exactos; eSpeak opcional, WhatsApp no oficial, marcas, activos y algunas licencias siguen pendientes. |
| Dependencias/vulnerabilidades | Parcial: 27 advisories atribuibles siguen abiertos (21 altos/6 moderados); OSV exit 1. El sentinel Hermes quedó separado del inventario atribuible; no es una auditoría de seguridad del código fuente. |
| SBOM | Parcial: seis SPDX de locks, website instalado, venv de desarrollo y tres imágenes AMD64 disponibles. Falta SBOM del runtime Python nativo, de ARM64 actual y de una distribución fijada. |
| Pruebas y compatibilidad | Raíz 138/138 (incluye fixture Linux corregido); módulos Hermes corregidos 176 pass/13 skip; telemetría 116/116; build/smoke ARM64 y AMD64 emulado pasan. Hosted run 48131939372 confirmó macOS ARM64, amd64 container y Policy/scripts verdes; falló Linux por el fixture ya corregido, el build ARM64 por sincronización del mirror Ubuntu y OSV/licencias por hallazgos abiertos. No hubo rerun con cambios locales, porque requeriría publicar. El subset CI amplio, Linux nativo en host real y AMD64 físico siguen pendientes. |

**Criterio de salida 1A:** no cumplido. Mantener sin distribuir hasta cerrar dependencias/avisos, licencias y atribuciones, SBOM de la distribución exacta, runner CI completo y CI hosted autorizado.

## Fase 1B — Simplificación del motor

**Estado:** completada para el alcance de infraestructura de desarrollo el 7 de diciembre de 2026. La Fase 1C comenzó después de esa revisión y sigue en curso. No se conectaron cuentas. La prueba de Fase 1B con Ollama directo no se usa como sustituto de la conversación Hermes→Ollama, que ahora tiene su propia evidencia en la sección 1C.

| Área | Implementado en código/documentado | Evidencia ejecutada en esta revisión | Pendiente |
| --- | --- | --- | --- |
| Slash, CLI, RPC, hooks, MCP y cron | `locked-v1` aplica allowlists, valida sobre JSON-RPC, bloquea discovery/registro/reconciliación MCP y deniega scheduler/rutas cron | Runner canónico: 138 regresiones pasan; incluye entrada inválida de método/params y pruebas MCP/cron. Gateway de imagen inició healthy; smoke confirma denegación de CLI clásico | Los canales siguen desactivados; las rutas/hooks de cada conector futuro requieren pruebas propias antes de habilitarlo |
| Plugins/providers | Admisión por identidad exacta; el diagnóstico cuenta imports/handlers efectivos y dependencias | En imagen ARM64 real, aislada sin red y con rootfs ro: el `PluginManager` descubrió 55 manifests y no importó ni inicializó plugins generales; el subsistema provider cargó la excepción `custom` local, `openai` ausente y endpoint loopback | Mantener allowlist vacía; no es aislamiento OS. Reauditar al cambiar plugins/providers o configurar canales |
| Herramientas efectivas | Config de CLI vacía y toolsets denegados por allowlist atómica | Resolver real de `tools.schemas.get_tool_definitions()` devolvió 0 schemas CLI; gateway denegó CLI clásico en el smoke | Cualquier API de administración futura debe aplicar allowlists en servidor |
| Telemetría | Shared metrics con consentimiento explícito; ZAUR mantiene `enabled: false` y `send: false` | Runner canónico pasó 116 pruebas runtime de relay, updates, desktop y migración de configuración; sin sinks externos activos | Sin pendiente de Fase 1B; telemetría sigue apagada por defecto |
| UI Hermes | Webapp/Dashboard no se habilitan; conservar fuente upstream y crear UI propia más adelante | Revisión de Webapp, dependencias y licencias no halló una frontera segura; ningún componente se reutilizó y el payload excluye interfaces desktop/web | No exponer UI upstream. La UI propia corresponde a su fase, tras validar su API |
| Payload y dependencias | Staging filtra Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/`, `tests-js/`, Photon y el bridge no oficial de WhatsApp; la fuente upstream se conserva salvo exclusiones declaradas | Build ARM64 y smoke históricos: 11.812 archivos; el smoke verificó la ausencia de Photon y del bridge antes de la poda de fuente. No se instaló `espeakng-loader` ni se incluyó binario/datos eSpeak en la imagen inspeccionada | Python `all` se conserva; validar el árbol actual y revisar dependencias/licencias antes de redistribuir |
| UI reutilizable | No se extrajo ningún componente: el renderer depende de paquetes compartidos, estado/API del Desktop y bridges de host, sin una frontera revisada para ZAUR | Ningún componente reutilizado ni API integrada | Revisar dependencias y licencias cuando se diseñe la UI propia en su fase correspondiente |
| Licencias y procedencia | Manifiesto de deltas, avisos y verificador local mantenidos; inventarios SPDX basados en locks | Verificador oficial de la fuente pasó previamente en copia limpia; no se reutilizaron componentes UI ni assets de Hermes. SBOM exacto de distribución y licencias de algunos assets quedan pendientes antes de distribuir | No distribuir hasta resolver avisos/assets y completar SBOM; firma upstream no verificada |
| Suite, simulador, sesión/persistencia | Regresiones runtime y de seguridad añadidas al árbol | Suite raíz 71/71; runner canónico 138 regresiones + 116 telemetría; payload 6/6; layout 10/10; cleanup 1/1; build de 3 imágenes ARM64 y smoke pasan; auditorías runtime plugin/provider/tools pasan | Python 3.13, AMD64 hosted, Linux nativo y CI completo siguen pendientes fuera de aceptación de infraestructura 1B |

**Criterio de salida 1B:** cumplido para el perfil locked de desarrollo: las regresiones canónicas, gates de telemetría, auditoría efectiva del runtime, build y smoke actual tienen evidencia ejecutada. La prueba directa incluida en esta fase solo confirma que Ollama responde; la conversación real Hermes→Ollama está registrada por separado en Fase 1C. El aislamiento nativo y licencias/SBOM de distribución permanecen como bloqueos para producción/publicación en las fases correspondientes.

**Validación de la Fase 1B (7 dic):** suite raíz 71/71; runner canónico Hermes 138 tests de locked/MCP/cron/sesiones/RPC y 116 de telemetría; payload 6/6; layout/preflight 10/10; cleanup 1/1; auditoría config/GitHub/Compose/límites y `git diff --check` pasan. Build ARM64 exit 0 creó Hermes, relay y backup. Smoke Compose exit 0 después de corregir el symlink Python del PM y cambiar el smoke para afirmar el bloqueo CLI esperado y consultar directamente el relay mock. La inspección dinámica real de la imagen registró 55 manifests y 0 imports/inicializaciones por el `PluginManager`; el subsistema provider cargó solo `custom`, con endpoint local y sin fallback. La resolución CLI dio 0 schemas y MCP quedó vacío. La inferencia directa Ollama `qwen3.5:4b` respondió `4` con `OLLAMA_NO_CLOUD=1`. Esa evidencia pertenece a 1B; la conversación real se registra por separado en 1C.

## Fase 1C — Inferencia local real

**Estado:** en curso; no se declara completada. Para probar ZAUR en macOS se construyó una imagen aislada con `network=none` y un relay por Docker exec stdio hacia un broker anfitrión de destino fijo `127.0.0.1:11434`. El broker solo admite inferencia local del modelo configurado, valida peticiones y limita contexto/salida/tiempo/tamaño. El runtime verificado ejecutó como UID 10001, rootfs de solo lectura, 4 GiB, 2 CPU, 128 PID, `cap_drop: ALL`, `no-new-privileges`; no publicó puertos ni montó carpetas del usuario o el socket Docker. La prueba se limita a este perfil experimental de desarrollo; no inicia formalmente la Fase 2 ni valida Linux de producción.

En el árbol probado el 9 dic, `qwen3.5:4b` respondió a prompts sintéticos en español e inglés mediante el CLI ZAUR. El contexto efectivo fue 4096; digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, cuantización `nvfp4`, runner MLX/GPU. Un ciclo real del perfil aislado de calculadora llamó `zaur_test_add`, persistió una fila tool con `tool_call_count=1` y devolvió `42`; el modelo devolvió la solicitud en un evento Ollama intermedio y el relay la retuvo hasta validar el evento terminal. Ollama siguió en loopback, cloud-off y sin fallback. El texto se transmite en fragmentos antes del evento terminal; las llamadas a herramientas solo se exponen tras completarse y validarse.

| Criterio | Estado y evidencia |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: `./zaur macos install`, `start`, `status`, `health`, `logs`, `chat`, `restart` y `stop` se ejecutaron con el perfil de contenedor aislado. Falta reproducibilidad en host limpio y confinamiento nativo de producción. |
| 2–3. Conexión mediante ZAUR y uso de Qwen | Superado para el perfil experimental macOS: dos conversaciones reales por ZAUR Engine; modelo/digest y contexto activo se confirmaron en Ollama. |
| 4. Conversaciones reales de varios turnos | Parcial: contexto de sesión y reanudación tras restart conservaron un número sintético; más escenarios multivuelta y separación aislada de sesiones quedan pendientes. |
| 5. Contexto, persistencia y sesiones independientes | Contexto activo 4096 confirmado y transcript se reanuda tras restart. Memoria semántica/de largo plazo, borrado y separación completa no están implementados/validados. |
| 6. Respuestas estructuradas | Parcial: el relay valida JSON Schema acotado y sus pruebas sintéticas pasan; falta una respuesta real del modelo validada por el esquema y los escenarios inválidos. |
| 7. Herramientas autorizadas y memoria | Tool calling superado solo en el perfil operator-only `calculator`: schema canónico, despacho, resultado y respuesta real están en evidencia. El perfil ordinario mantiene 0 schemas. Escritura/lectura/actualización/eliminación y recuperación semántica de memoria de largo plazo siguen pendientes. |
| 8–9. Sin fallback cloud y controles durante inferencia | Superado para el camino probado: proveedor `custom`, `fallback_model=null`, Ollama local y contenedor sin red. Requiere ampliar pruebas negativas y verificar comportamiento frente a un servidor Ollama hostil. |
| 10. Recuperación ante errores | Parcial: `install`, `start`, `status`, `health`, `chat` y `stop` se ejecutaron con runtime aislado; falta el ciclo `restart` completo y repetir pérdida de Ollama, timeout, cancelación y recuperación desde esta revisión. |
| 11. Rendimiento | Medición breve en caliente: primera salida observada ~0,76–3,56 s, turnos ~0,92–3,62 s y métricas de sesión 0,64–12,41 tok/s según prompt/condición; no es benchmark comparable. Sin medición fría controlada ni perfil completo de RAM/CPU. |
| 12. Regresiones | Suite raíz 238/238; runner canónico Hermes 113/113 en cinco archivos; bridge 35/35; extracción de catálogo 14/14. OSV sigue con hallazgos; CI hosted no repetido. |
| 13. Comandos de operación | `install`, `start`, `stop`, `restart`, `status`, `health`, `logs` y `chat` ejecutados; texto transmitido en vivo por fragmentos, mientras que tool calls se retienen hasta validar el evento terminal. |
| 14. Roadmap | Actualizado; Fase 1C sigue abierta y Fase 2 no se ha iniciado formalmente. |

La evidencia del tool calling está en `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/`; las demás evidencias y límites constan en [testing-and-ci.md](testing-and-ci.md). La ejecución aislada es experimental y no valida Linux nativo de producción, no inicia formalmente ni cierra la Fase 2, y no sustituye auditoría integral ni validación 24/7.

## Fase 2 — Confinamiento y operación

**Objetivo:** validar usuario de servicio, sistema de archivos y red en una instalación nativa Linux aislada.

Aceptación:

- VM/dispositivo Ubuntu 24.04 y Linux Mint 22.3 limpios en AMD64; instalar, actualizar, rollback, backup/restore y desinstalar conservando datos.
- Probar en proceso real reglas systemd, usuario, capacidades, sockets, permisos de Hermes/Ollama, IPv4/IPv6, logs y persistencia.
- Probar CI de construcción y runtime para ARM64 y AMD64; no se necesitan credenciales ni acceso CI a un repositorio Hermes separado.
- Revisar toolsets con Hermes; intentar llamadas prohibidas y confirmar denegación efectiva.
- Determinar si systemd nativo basta frente a prompt injection; hasta entonces no usar fuentes personales hostiles.

## Fase 3 — ZAUR Web

Aceptación:

- Revisar código exacto de APIs y protocolo gateway de Hermes `v0.23.6` en instalación funcional.
- Diseñar UI ZAUR multiplataforma para chat, modelo, sesiones, integraciones, permisos, cron, respaldos, logs y estado sin terminal rutinaria.
- Backend/puente mínimo solo si el gateway carece de controles de permiso necesarios; nunca duplicar loop de agente.
- Frontend, backend, gateway administrativo y Ollama enlazados solo a loopback o sockets Unix. Sin acceso LAN/remoto, túnel, proxy inverso externo ni Tailscale; conexiones salientes de conectores autorizados con destinos acotados.
- Autenticación local y autorización server-side; pruebas para CSRF, XSS, SSRF, DNS rebinding, Host/Origin hostiles y procesos/páginas locales no autorizados.
- Comprobación de listeners IPv4/IPv6 y prueba desde un segundo dispositivo de que panel y Ollama no son alcanzables. Autenticación y permisos de canales de mensajería independientes de la web.
- La Webapp upstream sigue desactivada hasta que sus capacidades de terminal/host-file se retiren o aíslen en backend.

## Fase 4 — Canales de comunicación

Evaluar Telegram y Slack primero por allowlist, permiso mínimo y control de operador. Habilitar canal solo con pruebas de identidad/no autorización y tras bloquear los comandos de autonomía del gateway. ZAUR no incorporará integraciones de WhatsApp; Telegram es el canal previsto. Teams depende de requisitos de organización; iMessage depende de un Mac puente continuo. No Siri.

## Fase 5 — Correo electrónico

Gmail/Outlook lectura, scopes OAuth mínimos, búsqueda y resúmenes. Adjuntos PDF/Word/imagen con tamaño/tipo permitidos, extractor local y límites de memoria. Pruebas sintéticas contra prompt injection y no-escritura, sin cuentas reales hasta cerrar riesgos.

## Fase 6 — Calendarios y automatizaciones

Outlook/Apple Calendar lectura y detección determinista de fechas/conflictos/tiempo libre. Crear o modificar eventos Apple tras confirmación concreta. Reutilizar el scheduler cron de Hermes solo para jobs configurados por el operador mediante operaciones y plantillas limitadas. Añadir resúmenes configurables por hora, zona, días, frecuencia, canal, fuentes y detalle; el modelo no puede crear jobs ni scripts arbitrarios.

## Fase 7 — Investigación e integraciones

- Navegación web y extracción separadas de conectores que manejan datos personales; dominios/rutas y salida de red acotados.
- Investigación académica/mercado y cambios/precios con fuentes citadas y timestamps.
- Documentos y archivos solo en raíces explícitamente autorizadas.
- GitHub PR/checks read-only; sin revisar código, commits, branches o merges.
- Plataformas educativas por API/mecanismo permitido; Home Assistant scopes/dispositivos permitidos y autorización por efecto.

## Fase 8 — Modelos y rendimiento

Medir en mini-PC AMD64: RAM/CPU/temperatura, latencia, throughput, carga bajo demanda, descarga de memoria, contexto, concurrencia, extracción de documentos y navegador. Elegir modelo/quant solo tras prueba real. Completar update/backup/restore/desinstalación macOS, instalación Mint limpia, inventario licencias y SBOM.

## Fase 9 — Auditoría integral de seguridad

**Bloqueante antes de publicar ZAUR o utilizarlo en producción con cuentas personales.** La seguridad se implementa en cada fase; esta fase verifica los límites completos y añade endurecimiento con evidencia operacional. No se considera superada mediante revisión estática, CI o escáneres automáticos solamente.

### Alcance obligatorio

- Auditoría completa del código heredado de Hermes, superficie de ataque, capacidades, rutas RPC/slash, hooks, plugins, skills, gateway y componentes no necesarios; eliminación progresiva con licencias, dependencias, delta y regresiones.
- Auditoría de dependencias directas/transitivas, vulnerabilidades, licencias, SBOM y procedencia de artefactos.
- Threat modeling actualizado para operador local, procesos locales, contenido hostil, servicios salientes, intrusos LAN y fallos del host; pentest controlado sin datos personales.
- Pruebas de prompt injection y de denegación para herramientas, aprobación, identidad, permisos, autorización de efectos y canales.
- Confinamiento efectivo de procesos: usuarios/grupos, capacidades, systemd, AppArmor, aislamiento de servicios y protección contra escalada de privilegios; medirlo en Linux Mint 22.3/Ubuntu 24.04 real.
- Protección de credenciales, scopes mínimos, rotación y redacción de logs; seguridad de cada integración y ausencia de escrituras no autorizadas.
- Restricciones del sistema de archivos y red: rutas permitidas, symlinks, permisos, egress autorizado, listeners loopback, sockets y pruebas negativas desde otro dispositivo.
- Seguridad de APIs internas y ZAUR Web: authn/authz server-side, CSRF, XSS, SSRF, DNS rebinding, Host/Origin y sesiones.
- Límites medidos de CPU, RAM, almacenamiento, procesos, concurrencia, tamaño de solicitudes, retención de logs y protección contra denegación de servicio.
- Backups cifrados con integridad, restauración completa verificada y recuperación ante fallos parciales. Actualizaciones fijadas/verificadas, backup previo, rollback y recuperación ante reinicio.
- Auditoría de privacidad: no hay datos, prompts, adjuntos, credenciales ni metadatos sensibles en logs, telemetría, CI, reportes o artefactos; probar ausencia de fuga.

### Criterio de aceptación

No quedan hallazgos críticos/altos abiertos sin mitigación aceptada; cada límite de seguridad tiene una prueba ejecutada y evidencia revisable; restore, rollback y recovery pasan; el acceso al panel desde otro dispositivo falla en IPv4 e IPv6; y no se conectan cuentas reales hasta cerrar y revisar esta fase y la Fase 10.

## Fase 10 — Validación 24/7

**Estado:** pendiente; bloqueante antes de producción y publicación estable.

**Criterio de aceptación:** completar una prueba continua de al menos 72 horas en el hardware y sistema operativo de producción, con cargas representativas, reinicios, Ollama no disponible, errores de red, agotamiento de disco/recursos, recuperación automática/manual y comprobaciones de privacidad. Deben conservarse métricas, logs redactados, eventos de reinicio y pruebas negativas. No sustituir por CI o Docker.

## Fase 11 — Publicación

**Estado:** pendiente; no iniciar hasta superar las fases obligatorias previas.

**Criterio de aceptación:** revisar licencia y atribuciones de cada componente redistribuido, SBOM exacto, procedencia verificable de fuentes y artefactos, build reproducible y firmado, instaladores/actualización/rollback, documentación y avisos, matriz de compatibilidad real y revisión final de seguridad. Publicar solo tras aprobación explícita del usuario; no está autorizada ninguna publicación en esta ejecución.
