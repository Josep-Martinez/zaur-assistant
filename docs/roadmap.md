# Roadmap y criterios de aceptación

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. En el árbol actual, rama `Fase_1C-Inferencia_local_real`, HEAD `0caba1c733d80ed74aab913e655d8d8ddecb6995`, el snapshot limpio actualizado cotejó 28.327 archivos upstream, 74 exclusiones, 84 deltas ZAUR (9 adiciones/75 modificaciones), 44 normalizaciones CRLF y 28.336 archivos / 277.072.534 bytes, sin diferencias inesperadas. Hash de snapshot `4bc2c1d3dcdfd0d6e0de80cd36066deb2d8d67e6699473b2b0ae6f281a6e6d60`; evidencia `.zaur/dev-evidence/20261208T170100Z-vendor-snapshot/`. La firma del pin no es verificable. Se preservaron las 74.975 rutas ignoradas del checkout y no se incluyeron en el snapshot. El rescan actual detecta 69 filas advisory/paquete/versión y 42 avisos canónicos; diez filas son coincidencias del placeholder `hermes-agent==0.0.0`. Quedan 32 IDs atribuibles distribuidos en 59 filas: 44 altas, 13 moderadas y 2 bajas; no quedan críticos en este corte. Website: minimatch 11.0.10/terser 5.51.3; Nix: brace-expansion actualizado por major e ip-address 10.7.4. `cross-spawn` y `websocket-driver` están actualizados en los locks pertinentes; siguen pendientes `tar@7` y otros paquetes. El escaneo termina con exit 1. SBOM de locks PNPM, website y Nix, website instalado e imágenes runtime ARM64/AMD64 emulada se generaron; el SBOM del entorno Python nativo sigue pendiente. Persisten incertidumbres legales y CI hosted pendiente.

| Criterio | Estado |
| --- | --- |
| Fuente Hermes, pin y delta ZAUR identificados | Pasado para correspondencia de contenido: tag `v0.23.6` objeto `da946250c0b2007b2a0b04efe51815849fa63ed3` → commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141` → tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`; snapshot actual: 9 adiciones, 75 modificaciones y 74 exclusiones. La verificación criptográfica de la firma sigue pendiente: `git verify-tag` devolvió `error: no signature found`. |
| Rutas, modos, contenido, EOL, ignored files y árbol limpio | Pasado sobre snapshot limpio de todos los archivos `engine/` rastreados con las ediciones actuales: 28.327 upstream + 9 adiciones = 28.336 archivos verificados en snapshot (recuento/bytes registrados en el artefacto de evidencia); 84 deltas (9/75), 44 EOL normalizados y cero diferencias inesperadas. Las rutas ignoradas se preservaron y excluyeron. Evidencia `.zaur/dev-evidence/20261208T170100Z-vendor-snapshot/`. |
| Instalación sin clone/submodules y sin construir UI | Evidencia previa del 7 dic: la instalación experimental desde un `git archive` utilizó `engine/` y launchers, sin clonar Hermes ni construir Web/Desktop/Website. No fue offline; descargó bootstrap y dependencias fijadas. El árbol de instalación de esta revisión no se reinstaló. |
| CI/CD, pins y layout | Validación local actual: validador de política, actionlint 1.7.12 con binario SHA-256 verificado y ShellCheck 0.9.0 pasan; GitHub Actions hosted no se ejecutó. `engine/.github/` sigue ausente. |
| Tests, build/runtime, compatibilidad | Raíz **137/137**; siete módulos modificados **166/166**; fixture de guardas 18/18; Ruff, Ruff format dirigido y `ty` pasan. El intento completo de Hermes CI agotó 900 s al 42,5%; su fixture incompatible con el guard que protege `/tmp` se corrigió y la prueba afectada pasó aisladamente; el runner completo todavía debe repetirse. Builds y smokes Docker ARM64 y AMD64 emulado pasan; los smokes verifican límites, ausencia de Photon/WhatsApp en la imagen, mock y persistencia. Evidencia `.zaur/dev-evidence/20261208T170000Z-compose-build-arm64-photon-removed/`, `.zaur/dev-evidence/20261208T170800Z-compose-build-amd64-emulated/` y `.zaur/dev-evidence/20261208T171200Z-command-guard-fixture/`. Hosted CI, AMD64 físico y Linux nativo siguen pendientes. |
| Dependencias, licencias, plugins, skills y recursos | Parcial: el OSV actual tiene 69 filas advisory/paquete/versión y 42 IDs canónicos (diez filas del placeholder `hermes-agent==0.0.0`; 32 IDs atribuibles en 59 filas: 44 altas, 13 moderadas y 2 bajas). No quedan críticos en este corte. Hallazgos `tar@7.5.x` y otros siguen abiertos; tar 8 no se admite globalmente por incompatibilidad comprobada y cuarentena. 919 entradas de licencia siguen `UNKNOWN`. El build dejó Photon y WhatsApp bridge fuera de la imagen; las fuentes se preservaron. Photon, eSpeak/WhatsApp opcionales, marcas y algunos recursos siguen con incertidumbre. SBOM runtime ARM64 y AMD64 emulado generados; SBOM Python nativo y distribución final faltan. |
| Instalación/operación Linux y confinamiento | Pendiente de Fase 2; no se validó Mint/Ubuntu, systemd/AppArmor, actualización/rollback ni confinamiento de host. No conectar cuentas reales. |

La medición de staging (11.588 archivos de payload) pertenece a una ejecución histórica de 1B; el snapshot de fuente actual contiene 28.336 archivos y 277.072.534 bytes (84 deltas: 9 adiciones y 75 modificaciones). Las cifras de staging no representan dependencias instaladas ni tamaño de imagen. Se conserva el extra Python `all`; su poda queda pendiente.

## Fase 1B — Simplificación del motor

**Estado:** completada para el alcance de infraestructura de desarrollo el 7 de diciembre de 2026. La Fase 1C comenzó después de esa revisión y sigue en curso. No se conectaron cuentas. La prueba de Fase 1B con Ollama directo no se usa como sustituto de la conversación Hermes→Ollama, que ahora tiene su propia evidencia en la sección 1C.

| Área | Implementado en código/documentado | Evidencia ejecutada en esta revisión | Pendiente |
| --- | --- | --- | --- |
| Slash, CLI, RPC, hooks, MCP y cron | `locked-v1` aplica allowlists, valida sobre JSON-RPC, bloquea discovery/registro/reconciliación MCP y deniega scheduler/rutas cron | Runner canónico: 138 regresiones pasan; incluye entrada inválida de método/params y pruebas MCP/cron. Gateway de imagen inició healthy; smoke confirma denegación de CLI clásico | Los canales siguen desactivados; las rutas/hooks de cada conector futuro requieren pruebas propias antes de habilitarlo |
| Plugins/providers | Admisión por identidad exacta; el diagnóstico cuenta imports/handlers efectivos y dependencias | En imagen ARM64 real, aislada sin red y con rootfs ro: el `PluginManager` descubrió 55 manifests y no importó ni inicializó plugins generales; el subsistema provider cargó la excepción `custom` local, `openai` ausente y endpoint loopback | Mantener allowlist vacía; no es aislamiento OS. Reauditar al cambiar plugins/providers o configurar canales |
| Herramientas efectivas | Config de CLI vacía y toolsets denegados por allowlist atómica | Resolver real de `tools.schemas.get_tool_definitions()` devolvió 0 schemas CLI; gateway denegó CLI clásico en el smoke | Cualquier API de administración futura debe aplicar allowlists en servidor |
| Telemetría | Shared metrics con consentimiento explícito; ZAUR mantiene `enabled: false` y `send: false` | Runner canónico pasó 116 pruebas runtime de relay, updates, desktop y migración de configuración; sin sinks externos activos | Sin pendiente de Fase 1B; telemetría sigue apagada por defecto |
| UI Hermes | Webapp/Dashboard no se habilitan; conservar fuente upstream y crear UI propia más adelante | Revisión de Webapp, dependencias y licencias no halló una frontera segura; ningún componente se reutilizó y el payload excluye interfaces desktop/web | No exponer UI upstream. La UI propia corresponde a su fase, tras validar su API |
| Payload y dependencias | Staging filtra Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/`, `tests-js/`, Photon y el bridge no oficial de WhatsApp; la fuente completa y pruebas upstream permanecen en `engine/` | Build ARM64 y smoke actuales: 11.812 archivos; el smoke verifica la ausencia de Photon y del bridge además de UI y source tree. No se instaló `espeakng-loader` ni se incluyó binario/datos eSpeak en la imagen inspeccionada | Python `all` se conserva; revisar dependencias y licencias del código fuente antes de redistribuir |
| UI reutilizable | No se extrajo ningún componente: el renderer depende de paquetes compartidos, estado/API del Desktop y bridges de host, sin una frontera revisada para ZAUR | Ningún componente reutilizado ni API integrada | Revisar dependencias y licencias cuando se diseñe la UI propia en su fase correspondiente |
| Licencias y procedencia | Manifiesto de deltas, avisos y verificador local mantenidos; inventarios SPDX basados en locks | Verificador oficial de la fuente pasó previamente en copia limpia; no se reutilizaron componentes UI ni assets de Hermes. SBOM exacto de distribución y licencias de algunos assets quedan pendientes antes de distribuir | No distribuir hasta resolver avisos/assets y completar SBOM; firma upstream no verificada |
| Suite, simulador, sesión/persistencia | Regresiones runtime y de seguridad añadidas al árbol | Suite raíz 71/71; runner canónico 138 regresiones + 116 telemetría; payload 6/6; layout 10/10; cleanup 1/1; build de 3 imágenes ARM64 y smoke pasan; auditorías runtime plugin/provider/tools pasan | Python 3.13, AMD64 hosted, Linux nativo y CI completo siguen pendientes fuera de aceptación de infraestructura 1B |

**Criterio de salida 1B:** cumplido para el perfil locked de desarrollo: las regresiones canónicas, gates de telemetría, auditoría efectiva del runtime, build y smoke actual tienen evidencia ejecutada. La prueba directa incluida en esta fase solo confirma que Ollama responde; la conversación real Hermes→Ollama está registrada por separado en Fase 1C. El aislamiento nativo y licencias/SBOM de distribución permanecen como bloqueos para producción/publicación en las fases correspondientes.

**Validación de la Fase 1B (7 dic):** suite raíz 71/71; runner canónico Hermes 138 tests de locked/MCP/cron/sesiones/RPC y 116 de telemetría; payload 6/6; layout/preflight 10/10; cleanup 1/1; auditoría config/GitHub/Compose/límites y `git diff --check` pasan. Build ARM64 exit 0 creó Hermes, relay y backup. Smoke Compose exit 0 después de corregir el symlink Python del PM y cambiar el smoke para afirmar el bloqueo CLI esperado y consultar directamente el relay mock. La inspección dinámica real de la imagen registró 55 manifests y 0 imports/inicializaciones por el `PluginManager`; el subsistema provider cargó solo `custom`, con endpoint local y sin fallback. La resolución CLI dio 0 schemas y MCP quedó vacío. La inferencia directa Ollama `qwen3.5:4b` respondió `4` con `OLLAMA_NO_CLOUD=1`. Esa evidencia pertenece a 1B; la conversación real se registra por separado en 1C.

## Fase 1C — Inferencia local real

**Estado:** en curso; no se declara completada. Ollama `0.40.21` se reinició después de crear `~/.ollama/server.json` con `disable_ollama_cloud: true` (modo 0600); el log del servidor confirma `Ollama cloud disabled: true`, el proceso observado recibió `OLLAMA_NO_CLOUD=1` y el listener era solo `127.0.0.1:11434`. El digest de `qwen3.5:4b` es `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, cuantización `nvfp4`; no se cargó ni usó el modelo. Al cierre se detuvo el servicio; para impedir el relanzamiento observado de LaunchServices, el job exacto permanece temporalmente deshabilitado. La evaluación independiente confirmó que el Seatbelt probado carece de límites efectivos RAM/procesos por tarea y permite loopback general. No se inició ZAUR ni se realizó inferencia en este árbol; `start`/`restart` siguen fallando cerrados con exit 65 y `--enable-launchd` con exit 17.

| Criterio | Estado y evidencia verificable (incluye registros previos) |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: instalación limpia anterior desde `git archive HEAD` utilizó código `engine/` y dependencias fijadas sin clonar Hermes. No existe todavía un launcher de arranque confinado repetible; `start`/`restart` se deniegan con exit 65. El entorno dev se reconstruyó con `uv sync --locked --group dev --no-install-project`, pero el motor no se arrancó en esta continuación. |
| 2–3. Conexión de ZAUR con Ollama y uso efectivo del modelo | Evidencia previa ejecutada: cliente ZAUR → WebSocket gateway Hermes → provider `custom` → Ollama loopback → `qwen3.5:4b`, con fallback nulo; no revalidado con el cliente/fingerprint actual. |
| 4. Conversaciones reales de varios turnos | Evidencia previa: diálogo sintético en español e inglés, seguimiento de instrucciones y cuatro turnos reales; ejecución actual pendiente por falta de confinamiento verificable. |
| 5. Contexto, persistencia y sesiones independientes | Evidencia previa con límites: transcript reanudado tras reinicio y sesiones separadas; el modelo recordó `PLUM-CEDAR-872` en un caso y falló recuperación semántica en otro. No acredita memoria de largo plazo ni revalidación actual. |
| 6. Respuestas estructuradas | Parcial: el modelo devolvió JSON válido en una prueba y JSON dentro de fences en otra; el cliente transmite texto y aún no valida un esquema estructurado en servidor. |
| 7. Herramientas autorizadas y memoria | Pendiente: no hay herramienta permitida ni perfil sintético de tool-call; cero schemas es el estado seguro de referencia. La regresión de memoria confirma denegación si falta el módulo de aprobación, pero no hay prueba de memoria larga/runtime. |
| 8–9. Sin fallback cloud y controles 1B durante inferencia | Ollama ahora tiene cloud desactivado de manera persistente en el host (`server.json`, log `cloud disabled: true`, proceso `OLLAMA_NO_CLOUD=1`); se confirmó modelo disponible y loopback, pero no se inició ZAUR ni se hizo inferencia porque el confinamiento macOS no es suficiente. Provider/fallback y pruebas runtime anteriores son históricos; plugins/hooks/cron no se auditaron desde runtime macOS actual. Loopback general previo no constituye sandbox. |
| 10. Recuperación ante errores | Parcial: timeout real pidió cancelar la admisión y la sesión pudo reanudarse; con Ollama detenido hubo reintentos locales, sin fallback, y el límite de cliente canceló tras 30 s. Reinicio del gateway, dos peticiones simultáneas y cola de Ollama también se probaron. Falta validar respuesta final legible ante modelo ausente, contexto excesivo, JSON inválido, cancelación confirmada en todos los estados y todos los ciclos de recuperación. |
| 11. Mediciones reales de rendimiento | Parcial: tres repeticiones por contexto 4096/8192, una fría y dos calientes; los resultados y límites están en [testing-and-ci.md](testing-and-ci.md). Muestra corta, solo M5/Metal/MLX, no es baseline de producción. |
| 12. Regresiones | Raíz 137/137, Python 3.14.9; siete módulos Hermes 166/166; fixture corregido 18/18; siete módulos con imports opcionales 412/412 tras `uv sync` igual al workflow. La repetición del subconjunto CI aún está en curso y no se marca aprobada hasta su exit final. Telemetría 116/116 es evidencia previa que no se repitió en esta revisión; nada de ello equivale a CI hosted ni a integración real repetida. |
| 13. Comandos de operación | Parcial: `ollama-check`, `health`, `chat`, `logs` y `status` están documentados. `start`/`restart` fallan cerrados (65); `--enable-launchd`/generación del LaunchAgent falla (17). `stop` ahora limita `launchctl bootout` al LaunchAgent exacto de ZAUR, tiene timeouts y falla si no puede verificar el job; no detiene gateways manuales ni ofrece un ciclo completo. El comportamiento se cubre en `tests/test_macos_zaur_cli.py`. |
| 14. Roadmap | Actualizado con el estado y evidencias reales; 1C sigue abierta. |

No se descargaron modelos. La inferencia y mediciones disponibles son históricas, únicamente con `qwen3.5:4b`. El cierre de servicios de esta ejecución se registra en [testing-and-ci.md](testing-and-ci.md). La Fase 2 permanece pendiente y no se inicia.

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

Evaluar Telegram y Slack primero por allowlist, permiso mínimo y control de operador. Habilitar canal solo con pruebas de identidad/no autorización y tras bloquear los comandos de autonomía del gateway. Teams depende de requisitos de organización; WhatsApp solo con API oficial/condiciones/coste compatible; iMessage depende de un Mac puente continuo. No Siri.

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
