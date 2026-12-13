# Roadmap y criterios de aceptación

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. El 13 de diciembre se verificó un snapshot limpio del árbol staged actual `6639c658`: 28.203 archivos upstream, 198 exclusiones deliberadas, 305 deltas ZAUR (23 adiciones), 44 normalizaciones CRLF, 28.226 archivos y cero diferencias inesperadas. SHA del inventario `93c0ba2c2f53d5e9765a8d130db6085721c62bf7409d468650b3a1156741a056`; evidencia `.zaur/dev-evidence/20261213T-memory-approved-context-block/`. Correspondencia con el árbol publicado verificada; la firma upstream no está disponible y la comparación no acredita autoría.

El OSV-Scanner 2.7.1 más reciente se ejecutó sobre `engine/pnpm-lock.yaml`, `engine/uv.lock` y el SPDX PNPM regenerado; sus fingerprints de lock/SBOM siguen siendo `68c7ad7d…71edd` y `c1e483c1…7fd956`. Resultado: 12 ocurrencias en 11 grupos por paquete/versión/advisory; diez son sentinel `hermes-agent==0.0.0` y un advisory real de terceros es `minimatch@11.0.9` (bajo, CVE-2026-141514 / GHSA-3924-r96c-gp9w), duplicado entre lock y SBOM. La versión corregida `11.0.10` no cumple todavía la cuarentena PNPM de 14 días; vence el 14 de diciembre de 2026 a las 19:39 UTC. No se desactivó ni eludió la cuarentena. Este resultado es sobre locks, no demuestra instalación o exposición del paquete en runtime. Evidencia: `.zaur/dev-evidence/20261209T-final-validation-post-cap/osv-after-sbom-summary.json`.

Photon, Desktop/Electron y los adaptadores no oficiales de WhatsApp se retiraron de los componentes ZAUR; Telegram sigue previsto para la Fase 4. La revisión de redistribución continúa abierta por eSpeak opcional, assets/marcas y licencias `UNKNOWN`/`NOASSERTION`. Los SPDX de locks no representan dependencias instaladas ni artefactos distribuidos; el SBOM Python es de desarrollo y los SBOM de imágenes disponibles son snapshots anteriores. CI hosted sigue sin repetirse sobre estos cambios y requiere autorización de push.

| Criterio | Estado |
| --- | --- |
| Fuente, pin y delta Hermes | Pasado para correspondencia de contenido Git: `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`. Firma criptográfica no verificada (`git verify-tag`: no signature). |
| Rutas, modos, contenido y archivos ignorados | Pasado en snapshot limpio de `engine/` a HEAD `4e6e77cc`: 28.203 archivos upstream, 198 exclusiones, 304 deltas (22 adiciones), 44 CRLF y cero diferencias inesperadas. El inventario de paths/modos/hashes está conservado; los artefactos ignorados se excluyeron del snapshot y no se borraron del checkout. |
| Instalación sin clone upstream | `./zaur macos install` construyó la imagen desde el `engine/` local, sin clonar Hermes ni construir UI. Es instalación experimental Docker de desarrollo, no instalación nativa limpia ni offline. |
| Componentes y licencias | Parcial: Photon, Desktop/Electron y componentes Nix de Desktop retirados; renderer Webapp se conserva; ZAUR no incorporará WhatsApp. eSpeak opcional, assets/marcas y declaraciones `UNKNOWN`/`NOASSERTION` aún requieren resolución antes de distribuir. |
| Dependencias/vulnerabilidades | Parcial: un advisory atribuible de baja severidad afecta `minimatch@11.0.9`, repetido en lock y SBOM; `11.0.10` queda bloqueada temporalmente por cuarentena hasta 2026-12-14 19:39 UTC. Diez grupos del placeholder local Hermes se evalúan contra el pin y no se cuentan como dependencias de terceros. OSV termina exit 1. |
| SBOM | Parcial: SPDX de locks, Python de desarrollo y SBOM SPDX del runtime experimental ARM64 actual (1.728 registros, 1.148 `NOASSERTION`). Falta runtime nativo Linux y SBOM de la distribución exacta; `UNKNOWN`/`NOASSERTION` no son aprobación legal. |
| Pruebas y compatibilidad | La suite raíz actual pasó 299/172; memoria/aprobación/provider/contexto/streaming, 331 pasaron/1 omitida; perfil/contexto/cliente live/supervisor, 86/37. La ejecución hosted `48131939372` es anterior (HEAD `62a2bcd`) y falló en Linux, build ARM64 por mirror APT y dependencias/licencias. No hubo rerun remoto; Linux nativo, AMD64 físico y distribución quedan pendientes. |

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

**Estado:** en curso; no se declara completada. En esta continuación se inició Docker Desktop con autorización, se reconstruyó la imagen desde el árbol actual y se probó el chat ZAUR→Ollama con el modelo fijado `qwen3.5:4b`. El chat mínimo sin herramientas y SQLite de solo lectura funcionaron con contexto 4096; el perfil de memoria aprobada falla con `context-overflow` antes de completar la inferencia, incluso con prompt mínimo y schema reducido. No se creó propuesta pendiente ni se escribió en SQLite. El caso real de add→restart→recall→patch→remove y la recuperación de errores de escritura siguen pendientes. La imagen de contenedor es una prueba de desarrollo experimental; no demuestra instalación nativa ni confinamiento Linux de producción. Esta validación no inicia formalmente la Fase 2.

En el árbol probado el 9 dic, `qwen3.5:4b` respondió a prompts sintéticos en español e inglés mediante el CLI ZAUR. El contexto efectivo fue 4096; digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, cuantización `nvfp4`, runner MLX/GPU. Un ciclo real del perfil aislado de calculadora llamó `zaur_test_add`, persistió una fila tool con `tool_call_count=1` y devolvió `42`; el modelo devolvió la solicitud en un evento Ollama intermedio y el relay la retuvo hasta validar el evento terminal. Ollama siguió en loopback, cloud-off y sin fallback. El texto se transmite en fragmentos antes del evento terminal; las llamadas a herramientas solo se exponen tras completarse y validarse.

| Criterio | Estado y evidencia |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: `install`, `start`, `status`, `health`, `chat`, `restart` y `stop` se ejecutaron con el perfil aislado Docker de macOS. Imagen `sha256:21df3d36…3370ffdf`; no es instalación nativa ni producción. |
| 2–3. Conexión mediante ZAUR y uso de Qwen | Superado en el perfil experimental: conversación real ZAUR→Engine→broker fijo→Ollama con `qwen3.5:4b`, digest `7f3251fa…bc7f2d13`, contexto efectivo 4096, provider `custom`, sin fallback. |
| 4. Conversaciones reales de varios turnos | Parcial: hay conversación multivuelta y reanudación de transcript tras reinicio con datos sintéticos; faltan más casos de sesión concurrente/aislamiento y matriz completa de reinicios. |
| 5. Contexto, persistencia y sesiones independientes | Contexto 4096 confirmado para chat básico y memoria SQLite de solo lectura. FTS5 es léxico, no semántico. El código implementa batches atómicos y `patch/remove` fijados a la entrada revisada con digest del operador; las pruebas deterministas pasan. La herramienta de memoria aprobada desborda el contexto antes de completar una llamada en vivo; por tanto la persistencia, patch/remove y separación de ámbitos aún no se han validado en ese runtime. |
| 6. Respuestas estructuradas | Superado para el camino auxiliar de Hermes: `call_llm` solicitó a Qwen un objeto `session_title` con JSON Schema estricto; el resultado fue validado en servidor y el registro confirma `model=qwen3.5:4b`, `provider=custom`, `schema_valid=true`. Evidencia sanitizada `final-checks/live-json-schema-final-image.json`. No equivale a una API pública de salida estructurada. |
| 7. Herramientas autorizadas y memoria | Tool calling real superado solo en el perfil operator-only `calculator`: Qwen solicitó `zaur_test_add(17,25)`, el dispatcher validó y ejecutó una vez, y Qwen respondió `42`. Perfil ordinario: cero schemas. Afirmación textual del modelo no autorizó ni escribió memoria; la aprobación nativa requiere digest mostrado al operador. |
| 8–9. Sin fallback cloud y controles durante inferencia | Superado para esta ruta comprobada: provider `custom`, `fallback_model=null`, servidor Ollama loopback y contenedor `network=none`; límites observados UID 10001, rootfs RO, 4 GiB, 2 CPU, PID 128, cero puertos. No equivale a aislamiento de producción. |
| 10. Recuperación ante errores | Parcial: arranque, health, chat, reinicio y parada se ejecutaron en la revisión de la imagen anterior. El bridge rechaza cabeceras/cuerpos lentos con deadline absoluto; prueba de loopback confirmó `408` y atención de health posterior. No se repitió recuperación integrada sobre `4e6e77cc`; siguen pendientes la caída de Ollama, cancelación, fallos DB y matriz completa. |
| 11. Rendimiento | Una muestra caliente de chat transmitido en vivo: 21 deltas, primera salida 2,228 s, final 3,034 s, 21 tokens de salida, contexto 4096; métricas de sesión 7,18 tok/s. No es benchmark ni medición fría comparable. |
| 12. Regresiones | En el árbol de esta continuación: suite raíz **299 pasadas y 172 subpruebas**; memoria/aprobación/provider/contexto/streaming **331 pasadas, 1 omitida**; perfil/contexto/cliente live/supervisor **86 pasadas y 37 subpruebas**. Son suites locales y dirigidas, no toda la suite Hermes ni CI hosted. Bridge 49/85 y approval/memory 81/1 omission son resultados históricos de otra revisión, no se atribuyen al árbol actual. |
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
- Panel local complementario para chat, identidad/persona, instrucciones, perfil/preferencias, memoria con procedencia, tareas, automatizaciones, listas, integraciones, permisos/aprobaciones, actividad, modelo Ollama, backups/logs/estado.
- El usuario puede administrar persona, preferencias y operaciones habituales conversando; la web no será necesaria para cada tarea.
- Backend/puente mínimo solo si el gateway carece de controles de permiso necesarios; nunca duplicar loop de agente.
- Frontend, backend, gateway administrativo y Ollama enlazados solo a loopback o sockets Unix. Sin acceso LAN/remoto, túnel, proxy inverso externo ni Tailscale; conexiones salientes de conectores autorizados con destinos acotados.
- Autenticación local y autorización server-side; pruebas para CSRF, XSS, SSRF, DNS rebinding, Host/Origin hostiles y procesos/páginas locales no autorizados.
- Comprobación de listeners IPv4/IPv6 y prueba desde un segundo dispositivo de que panel y Ollama no son alcanzables. Autenticación y permisos de canales de mensajería independientes de la web.
- La Webapp upstream sigue desactivada hasta que sus capacidades de terminal/host-file se retiren o aíslen en backend.

## Fase 4 — Canales de comunicación

Telegram es el canal principal previsto. Habilitarlo solo tras demostrar identidad del propietario, autorización de cada acción, aislamiento de memoria frente a terceros, bloqueo server-side de comandos administrativos no autorizados, continuidad de tareas y denegación ante origen no autenticado. Documentar la privacidad que depende de Telegram y no publicar ZAUR Web. Probar mensajes, archivos sintéticos y errores de entrega. Notas de voz se añaden solo tras evaluar STT/TTS local en Fase 8. No WhatsApp ni Siri.

## Fase 5 — Correo electrónico

Gmail/Outlook solo lectura, scopes OAuth mínimos, búsqueda, clasificación informativa, resúmenes, alertas de correo urgente y lectura de adjuntos con tipo/tamaño permitidos mediante extractor local y límites de memoria. Puede preparar un borrador como texto, pero no enviar correo ni editar etiquetas/reglas automáticamente. Pruebas sintéticas de prompt injection, procedencia y no-escritura; sin cuentas reales hasta cerrar riesgos. El usuario puede pedir estas operaciones conversando.

## Fase 6 — Calendarios y automatizaciones

Outlook Calendar es de solo lectura; Apple Calendar permite lecturas y escrituras únicamente tras confirmación exacta de la acción. Detección determinista de fechas, conflictos, disponibilidad y huecos. Implementar trabajos persistentes sobre el gateway/runtime existente, sin un segundo loop: id, objetivo, prioridad, plazo, progreso, resultado, permisos por trabajo, cancelación, pausa, reanudación tras reinicios y reintentos limitados.

Estados mínimos: pendiente, en ejecución, esperando autorización/información, completada, fallida y cancelada. El estado terminal se registra después del efecto verificado; idempotencia/outbox evita duplicados y la recuperación detecta trabajos vencidos o interrumpidos.

Permitir consultar/modificar prioridad/cancelar trabajos conversando. Automatizaciones periódicas y seguimientos mantienen origen/destino/scopes propios; una ejecución background no hereda privilegios del propietario. Horarios de silencio, prioridades, cuotas, deduplicación y límites de avisos; no enviar mensajes si nada requiere atención. Empezar por recordatorios puntuales y reglas configurables limitadas, no scripts ni cron de usuario arbitrarios. Validar resumen 07:00, comprobación 15:00, preparación 21:00 y planificación semanal en sábado 09:30 con fuentes sintéticas y zona horaria configurable (`Europe/Madrid` por defecto).

## Fase 7 — Investigación e integraciones

- Navegación web y extracción separadas de conectores que manejan datos personales; dominios/rutas y salida de red acotados.
- Investigación académica/mercado y cambios/precios con fuentes citadas y timestamps.
- Documentos y archivos solo en raíces explícitamente autorizadas.
- GitHub PR/checks read-only; sin revisar código, commits, branches o merges.
- Plataformas educativas por API/mecanismo permitido; Home Assistant scopes/dispositivos permitidos y autorización por efecto.
- Listas persistentes y contactos profesionales con procedencia, motivo y próximas acciones; seguimiento a demanda o bajo recordatorios autorizados.
- Seguimiento de entregas distingue PR/checks, ausencia de PR, checks fallidos, borrador y pendiente de comprobación; fecha y fuente deben constar y no se infieren estados ausentes.
- Búsqueda de ofertas según criterios explícitos y alertas solo cuando se cumplen; sin compras automáticas.

## Fase 8 — Modelos y rendimiento

Evaluar conversación natural en español de España, seguimiento de instrucciones, memoria formulada de otra forma, function/tool calling, JSON, tareas interrumpidas/reanudadas y seguridad ante contenido hostil. Medir en mini-PC AMD64 RAM/CPU/temperatura, latencia, primer token, tokens/s, carga bajo demanda, descarga de memoria, contexto 4096, concurrencia, extracción local y voz STT/TTS. No descargar otro modelo hasta autorización específica; comparar solo artefactos fijados y locales cuando esté autorizada la prueba. Completar update/backup/restore/desinstalación macOS, instalación Mint limpia, inventario de licencias y SBOM del runtime exacto.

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
