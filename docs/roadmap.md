# Roadmap y criterios de aceptación

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. El 13 de diciembre se verificó un snapshot limpio de `engine/` correspondiente a HEAD `4e6e77cc`: 28.203 archivos upstream, 198 exclusiones deliberadas, 304 deltas ZAUR (22 adiciones), 44 normalizaciones CRLF, 28.225 archivos y cero diferencias inesperadas. SHA del inventario `609b254a1a9a2e73a0960d613e560b1462ed8e12d829f4d5c03dfeb77571ad04`; evidencia `.zaur/dev-evidence/20261213T-memory-stability-post-4e6e77cc/hermes-provenance-current.log`. Correspondencia con el árbol publicado verificada; la firma upstream no está disponible y la comparación no acredita autoría.

El OSV-Scanner 2.7.1 más reciente se ejecutó sobre `engine/pnpm-lock.yaml`, `engine/uv.lock` y el SPDX PNPM regenerado; sus fingerprints de lock/SBOM siguen siendo `68c7ad7d…71edd` y `c1e483c1…7fd956`. Resultado: 12 ocurrencias en 11 grupos por paquete/versión/advisory; diez son sentinel `hermes-agent==0.0.0` y un advisory real de terceros es `minimatch@11.0.9` (bajo, CVE-2026-141514 / GHSA-3924-r96c-gp9w), duplicado entre lock y SBOM. La versión corregida `11.0.10` no cumple todavía la cuarentena PNPM de 14 días; vence el 14 de diciembre de 2026 a las 19:39 UTC. No se desactivó ni eludió la cuarentena. Este resultado es sobre locks, no demuestra instalación o exposición del paquete en runtime. Evidencia: `.zaur/dev-evidence/20261209T-final-validation-post-cap/osv-after-sbom-summary.json`.

Photon, Desktop/Electron y los adaptadores no oficiales de WhatsApp se retiraron de los componentes ZAUR; Telegram sigue previsto para la Fase 4. La revisión de redistribución continúa abierta por eSpeak opcional, assets/marcas y licencias `UNKNOWN`/`NOASSERTION`. Los SPDX de locks no representan dependencias instaladas ni artefactos distribuidos; el SBOM Python es de desarrollo y los SBOM de imágenes disponibles son snapshots anteriores. CI hosted sigue sin repetirse sobre estos cambios y requiere autorización de push.

| Criterio | Estado |
| --- | --- |
| Fuente, pin y delta Hermes | Pasado para correspondencia de contenido Git: `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`. Firma criptográfica no verificada (`git verify-tag`: no signature). |
| Rutas, modos, contenido y archivos ignorados | Pasado en snapshot limpio de `engine/` a HEAD `4e6e77cc`: 28.203 archivos upstream, 198 exclusiones, 304 deltas (22 adiciones), 44 CRLF y cero diferencias inesperadas. El inventario de paths/modos/hashes está conservado; los artefactos ignorados se excluyeron del snapshot y no se borraron del checkout. |
| Instalación sin clone upstream | `./zaur macos install` construyó la imagen desde el `engine/` local, sin clonar Hermes ni construir UI. Es instalación experimental Docker de desarrollo, no instalación nativa limpia ni offline. |
| Componentes y licencias | Parcial: Photon, Desktop/Electron y componentes Nix de Desktop retirados; renderer Webapp se conserva; ZAUR no incorporará WhatsApp. eSpeak opcional, assets/marcas y declaraciones `UNKNOWN`/`NOASSERTION` aún requieren resolución antes de distribuir. |
| Dependencias/vulnerabilidades | Parcial: un advisory atribuible de baja severidad afecta `minimatch@11.0.9`, repetido en lock y SBOM; `11.0.10` queda bloqueada temporalmente por cuarentena hasta 2026-12-14 19:39 UTC. Diez grupos del placeholder local Hermes se evalúan contra el pin y no se cuentan como dependencias de terceros. OSV termina exit 1. |
| SBOM | Parcial: SPDX de locks (incluido PNPM vigente de 938 paquetes), SBOM Python de desarrollo y snapshots previos de imágenes disponibles. Falta SBOM del entorno runtime actual/ARM64 y de la distribución fijada; `UNKNOWN`/`NOASSERTION` no son aprobación legal. |
| Pruebas y compatibilidad | HEAD `4e6e77cc` pasó suite raíz 297 pruebas/172 subpruebas, 77 pruebas dirigidas de memoria/aprobación/provider y 18 de CLI. La ejecución hosted `48131939372` es anterior (HEAD `62a2bcd`) y falló en Linux, build ARM64 por mirror APT y dependencias/licencias. No hubo rerun remoto; Linux nativo, AMD64 físico y distribución quedan pendientes. |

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

**Estado:** en curso; no se declara completada. Para probar ZAUR en macOS se construyó anteriormente la imagen `sha256:21df3d36021bd8e1931dff6f4464671c7150a21129ca2f781f6170b13370ffdf`, aislada con `network=none` y un relay por Docker exec stdio hacia un broker anfitrión de destino fijo `127.0.0.1:11434`. Ese runtime comprobó UID 10001, rootfs de solo lectura, 4 GiB, 2 CPU, 128 PID, `cap_drop: ALL`, `no-new-privileges`, cero puertos y sin mounts personales/socket Docker; la imagen corresponde a una revisión anterior a HEAD `4e6e77cc` y no se reconstruyó ahora. El 13 dic pasaron 297 pruebas raíz/172 subpruebas y 77 pruebas focales de memoria, pero no se pudo iniciar Docker ni repetir inferencia ZAUR porque el daemon estaba detenido. Se deja el ciclo runtime actual pendiente. Esta validación experimental no inicia formalmente la Fase 2 ni valida Linux de producción.

En el árbol probado el 9 dic, `qwen3.5:4b` respondió a prompts sintéticos en español e inglés mediante el CLI ZAUR. El contexto efectivo fue 4096; digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, cuantización `nvfp4`, runner MLX/GPU. Un ciclo real del perfil aislado de calculadora llamó `zaur_test_add`, persistió una fila tool con `tool_call_count=1` y devolvió `42`; el modelo devolvió la solicitud en un evento Ollama intermedio y el relay la retuvo hasta validar el evento terminal. Ollama siguió en loopback, cloud-off y sin fallback. El texto se transmite en fragmentos antes del evento terminal; las llamadas a herramientas solo se exponen tras completarse y validarse.

| Criterio | Estado y evidencia |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: `install`, `start`, `status`, `health`, `chat`, `restart` y `stop` se ejecutaron con el perfil aislado Docker de macOS. Imagen `sha256:21df3d36…3370ffdf`; no es instalación nativa ni producción. |
| 2–3. Conexión mediante ZAUR y uso de Qwen | Superado en el perfil experimental: conversación real ZAUR→Engine→broker fijo→Ollama con `qwen3.5:4b`, digest `7f3251fa…bc7f2d13`, contexto efectivo 4096, provider `custom`, sin fallback. |
| 4. Conversaciones reales de varios turnos | Parcial: hay conversación multivuelta y reanudación de transcript tras reinicio con datos sintéticos; faltan más casos de sesión concurrente/aislamiento y matriz completa de reinicios. |
| 5. Contexto, persistencia y sesiones independientes | Contexto 4096 confirmado en la prueba anterior. La memoria SQLite sintética se añade tras aprobación; FTS5 es léxico, no semántico. HEAD `4e6e77cc` implementa batches atómicos y una operación `patch/remove` fijada a la entrada revisada con digest del operador; tests deterministas pasan, pero esa función no se ejecutó live en la imagen exacta. |
| 6. Respuestas estructuradas | Superado para el camino auxiliar de Hermes: `call_llm` solicitó a Qwen un objeto `session_title` con JSON Schema estricto; el resultado fue validado en servidor y el registro confirma `model=qwen3.5:4b`, `provider=custom`, `schema_valid=true`. Evidencia sanitizada `final-checks/live-json-schema-final-image.json`. No equivale a una API pública de salida estructurada. |
| 7. Herramientas autorizadas y memoria | Tool calling real superado solo en el perfil operator-only `calculator`: Qwen solicitó `zaur_test_add(17,25)`, el dispatcher validó y ejecutó una vez, y Qwen respondió `42`. Perfil ordinario: cero schemas. Afirmación textual del modelo no autorizó ni escribió memoria; la aprobación nativa requiere digest mostrado al operador. |
| 8–9. Sin fallback cloud y controles durante inferencia | Superado para esta ruta comprobada: provider `custom`, `fallback_model=null`, servidor Ollama loopback y contenedor `network=none`; límites observados UID 10001, rootfs RO, 4 GiB, 2 CPU, PID 128, cero puertos. No equivale a aislamiento de producción. |
| 10. Recuperación ante errores | Parcial: arranque, health, chat, reinicio y parada se ejecutaron en la revisión de la imagen anterior. El bridge rechaza cabeceras/cuerpos lentos con deadline absoluto; prueba de loopback confirmó `408` y atención de health posterior. No se repitió recuperación integrada sobre `4e6e77cc`; siguen pendientes la caída de Ollama, cancelación, fallos DB y matriz completa. |
| 11. Rendimiento | Una muestra caliente de chat transmitido en vivo: 21 deltas, primera salida 2,228 s, final 3,034 s, 21 tokens de salida, contexto 4096; métricas de sesión 7,18 tok/s. No es benchmark ni medición fría comparable. |
| 12. Regresiones | En HEAD `4e6e77cc`: suite raíz **297 pasadas y 172 subpruebas**; memoria/aprobación/provider **77/77**; CLI de memoria **18/18**. Son suites locales y dirigidas, no toda la suite Hermes ni CI hosted. Bridge 49/85 y approval/memory 81/1 omission son resultados históricos de otra revisión, no se atribuyen a este HEAD. |
| 13. Comandos de operación | `install`, `start`, `stop`, `restart`, `status`, `health`, `logs`, `chat` y revisión de memoria pending/preview/approve/reject se ejecutaron; texto en vivo y tool call validado antes del despacho. |
| 14. Roadmap | Actualizado; Fase 1C sigue abierta y Fase 2 no se ha iniciado formalmente. |

Las pruebas y conversaciones citadas están en `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/`; las limitaciones y resultados completos constan en [testing-and-ci.md](testing-and-ci.md). La ejecución es experimental, no inicia formalmente la Fase 2 ni valida Linux de producción, y no sustituye auditoría integral ni validación 24/7.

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
