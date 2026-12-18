# Roadmap y criterios de aceptación

## Snapshot de continuidad — 18 de diciembre de 2026

**Código verificado:** motor `127cf57a`; validación live construida desde HEAD `e19b0d17`; documentación actualizada hasta `1ca6bb0e` antes de este checkpoint. Rama `Fase_1C-Inferencia_local_real`; ref remota local conocida `585b157fc674ffa2db9176b9613f791f2bbe58d1`, 97 commits por delante según refs locales (sin fetch); sin push. La procedencia Hermes pasó en snapshot limpio más overlay de los siete archivos `engine/` modificados: 27.426 archivos upstream, 975 exclusiones, 338 deltas locales (26 altas, 312 modificaciones), 44 EOL normalizados, 27.452 archivos y cero diferencias inesperadas; la firma criptográfica sigue sin verificar. Los cuatro shards canónicos se completaron localmente en macOS ARM64, cuatro workers, sobre el snapshot de engine `1d55b568`: 1/4, 1.224 archivos, 13.093 pruebas, 261 omitidas; 2/4, 1.223 archivos, 13.363 pruebas, 262 omitidas; 3/4 y 4/4, 1.223 archivos cada uno, exit 0, sin totales de subtests/omisiones conservados. La cobertura marcada Linux/Windows no queda validada en macOS. CI hosted sigue fallido en el remoto y no valida estos commits locales.

**Fase 1A parcial.** OSV-Scanner de source/locks exit 1 por diez avisos del placeholder Hermes `0.0.0`; el scan actual no detecta Vite ni website. La imagen ARM64 reconstruida desde `6791e159` tiene SBOM de 321 paquetes/3.860 archivos y Docker Scout encontró 59 findings en 16 PURLs (2 altos, 51 medios, 6 bajos). Licencias: 389 ocurrencias `UNKNOWN` agrupadas en 379 PURLs, sin dictamen de redistribución. CI hosted no se ejecutó sobre estos commits. Evidencia: `docs/research/sbom/README.md` y `.zaur/dev-evidence/20261217T-runtime-sbom-6791e159/summary.json`.

**Fase 1C parcial.** La imagen exacta `sha256:9e705baf…`, construida desde el cambio `127cf57a`, validó en vivo memoria add/patch/remove aprobada por digest, persistencia/reinicio, paráfrasis de recuperación y ausencia en SQLite/FTS5 tras borrar. También pasó `zaur_test_add` y cancelación de streaming con recuperación posterior. La evidencia anterior de `sha256:8b11582d…` queda histórica. El caso nuevo es un único recuerdo sintético: evaluación representativa de recall y aislamiento multi-scope siguen abiertos. Contexto de Ollama observado 4096; ocupación por solicitud no medida. JSON general y matriz integral de fallos siguen pendientes. Evidencia actual: `.zaur/dev-evidence/20261218T-live-memory-mutation-final/RESULTS.md`.

La suite raíz ZAUR del árbol actual pasó 314 pruebas con el venv existente. Un intento de ejecutar todos los tests Hermes como un único proceso se interrumpió a 0% después de unos tres minutos sin resumen; no se declara pasada. Los cuatro shards históricos se ejecutaron sobre `1d55b568`, anterior al cambio de motor `127cf57a`. Evidencia de esta repetición: `.zaur/dev-evidence/20261218T-root-suite-current/RESULTS.md`.

**Validación live actualizada:** en la imagen ARM64 `sha256:9e705baf…`, el cambio natural de ventana a pasillo pasó por `patch` nativo con digest, la paráfrasis recuperó pasillo y `remove` aprobado dejó SQLite/FTS5 sin el recuerdo; rechazo, digest incorrecto, replay y reinicio se verificaron. También pasó `zaur_test_add` una vez y cancelación después del primer fragmento visible, seguida de health y chat `OK`. Es una prueba de un recuerdo sintético, no la evaluación representativa ≥90%. El modo Compose `ollama` no pudo alcanzar Ollama del host desde la red `internal`; el smoke live válido usó el broker stdio y red `none`. Contexto efectivo por solicitud, JSON general y matriz integral siguen abiertos. La app Ollama se relanzó automáticamente; después se deshabilitó temporalmente el servicio de app `gui/501/application.com.electron.ollama.57527747.57527757`, y dos comprobaciones confirmaron que no quedan proceso, modelo cargado ni listener 11434. Restauración: `launchctl enable gui/501/application.com.electron.ollama.57527747.57527757 && open -a Ollama`. No se editó configuración persistente de inicio. Evidencia `.zaur/dev-evidence/20261218T-live-memory-mutation-final/RESULTS.md`.

Open Instinct continúa como referencia documentada; esta revisión no incorporó sus componentes funcionales. No se conectaron cuentas. La Fase 2 no se inició formalmente. Criterios históricos que siguen abajo conservan sus fechas y no sustituyen este snapshot.

El detalle de estados anteriores en las secciones siguientes conserva su fecha y revisión; no sustituye este snapshot actual.

## Fase 0 — Arquitectura y planificación

**Estado:** completada documentalmente; los documentos reflejan ya el estado de implementación y los límites reales.

- AGENTS y skills ubicadas en `.agents/skills/`; las invariantes de red y la fase de seguridad final se aplican desde el inicio. En esta sesión `.agents/` no tiene permiso de escritura, por lo que las skills locales existentes no se pudieron editar; sus requisitos quedan registrados en AGENTS y los documentos del proyecto.
- ADR, arquitectura, riesgos, investigación y pruebas con decisiones documentadas.
- Se conserva la licencia MIT.

## Fase 1A — Incorporación de Hermes

**Estado:** parcial. Los cuatro shards canónicos se ejecutaron con exit 0 sobre `engine/` en `1d55b568`, macOS ARM64 y cuatro workers; los conteos de los shards 3/4 y 4/4 no se conservaron. Es cobertura de runner local con skips de plataforma, no reemplaza CI/Linux/Windows. La firma upstream no está verificada criptográficamente. El resto de este apartado conserva inventarios y resultados históricos por los commits allí citados; no los presentes como estado del snapshot actual. Pin `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`.

El rescan OSV-Scanner 2.7.1 del 15 dic sobre cuatro locks registró 21 ocurrencias, deduplicadas en 11 pares advisory/PURL: diez del sentinel `hermes-agent==0.0.0` y una de GHSA-3924/CVE-2026-141514 para `minimatch@11.0.9`. Docker Scout 1.28.0 sobre la imagen exacta ARM64 `49cd126c…` reportó 75 IDs/findings, 18 PURLs (1 alta, 66 medias, 8 bajas) y 66 licencias `NOASSERTION`; aún falta el triage de esos paquetes. El informe y hashes están en `.zaur/dev-evidence/20261215T-image-audit-37002153/RESULTS.md`. Las vulnerabilidades posteriores del mantenedor amplían el fix completo conocido a `11.0.12`; no se eludirá `minimumReleaseAge: 20160`, por lo que su elegibilidad llega el 22 de diciembre a las 18:07:54 UTC. `11.0.13` se publicó el 12 de diciembre y queda bajo cuarentena hasta el 26 de diciembre a las 22:12:50 UTC. El escaneo de licencias registró 383 ocurrencias `UNKNOWN` antes de deduplicar. Evidencia y metadatos en `docs/research/sbom/README.md` y `.zaur/dev-evidence/20261214T-final-live-p0/`.

El sitio promocional Docusaurus de Hermes se retiró controladamente del árbol: no forma parte del runtime ni de ZAUR Web, tenía un lock con `css-what@6.2.2`, afectado por tres advisories y contenía arte editorial sin concesión de redistribución verificada. Se retiraron el código del sitio, el lock/SBOM activos y esas imágenes; se conserva `engine/web/` (Hermes Webapp) y Desktop mantiene su catálogo sin arte opcional. La cuarentena no se desactivó ni se eludió. Los snapshots e informes históricos se conservan como tales. Fuentes: [GHSA-2xp8](https://github.com/advisories/GHSA-2xp8-p559-r942), [GHSA-4x64](https://github.com/advisories/GHSA-4x64-245j-54h4), [GHSA-9j36](https://github.com/advisories/GHSA-9j36-46c5-8qff); [release 8.1.0](https://github.com/fb55/css-what/releases/tag/v8.1.0).

El advisory de Hermes [GHSA-8hwc-9vw4-p6q9](https://github.com/NousResearch/hermes-agent/security/advisories/GHSA-8hwc-9vw4-p6q9) sobre `/goal gate add` y ejecución de shell afecta `>=0.20.1,<0.21.1`; el pin ZAUR `v0.23.6` queda fuera de ese rango y el árbol contiene controles owner/admin y una prueba negativa de non-admin. Aun así, el riesgo del mecanismo permanece abierto hasta verificar el bloqueo del perfil locked por la entrada real del gateway y la configuración final; la exclusión de canales por sí sola no prueba ese bloqueo.

Photon, Desktop/Electron, el website promocional y los adaptadores no oficiales de WhatsApp se retiraron de los componentes ZAUR; Telegram sigue previsto para la Fase 4 y Hermes Webapp se conserva. La revisión de redistribución continúa abierta por eSpeak opcional, assets/marcas y licencias `UNKNOWN`/`NOASSERTION`. El SBOM runtime ARM64 del snapshot `c6bf2543` tiene 1.413 registros, 1.145 licencias declaradas `NOASSERTION`; Docker Scout informa 43 paquetes y 123 advisories únicos, pendientes de triage. No es SBOM de distribución ni aprobación legal. CI hosted no se ejecutó sobre estos commits; requiere autorización de push a la rama actual.

| Criterio | Estado |
| --- | --- |
| Fuente, pin y delta Hermes | Pasado para correspondencia de contenido Git: `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`. Firma criptográfica no verificada (`git verify-tag`: no signature). |
| Rutas, modos, contenido y archivos ignorados | Pasado para el commit `ff341a11` en un worktree limpio temporal: 27.426 archivos upstream, 975 exclusiones, 301 deltas (26 adiciones), 44 CRLF y cero diferencias inesperadas; 246.373.939 bytes verificados. El checkout principal contiene además 137.663 paths locales ignorados, incluidos `.hermes/` y cachés de pytest; se conservaron intactos. |
| Instalación sin clone upstream | `./zaur macos install` construyó la imagen desde el `engine/` local, sin clonar Hermes ni construir UI. Es instalación experimental Docker de desarrollo, no instalación nativa limpia ni offline. |
| Componentes y licencias | Parcial: Photon, Desktop/Electron y componentes Nix de Desktop retirados; renderer Webapp se conserva; ZAUR no incorporará WhatsApp. eSpeak opcional, assets/marcas y declaraciones `UNKNOWN`/`NOASSERTION` aún requieren resolución antes de distribuir. |
| Dependencias/vulnerabilidades | Parcial: OSV de source del 15 dic (21 ocurrencias; 11 pares deduplicados, diez del sentinel y uno de `minimatch@11.0.9`) y Docker Scout de la imagen exacta ARM64 `37002153` (18 PURLs, 75 IDs/findings); queda triage de runtime y dependencias. Los diez advisories placeholder se evaluaron individualmente contra código v0.23.6 en `docs/research/hermes-placeholder-advisory-review.md`; el workflow remoto sigue detectando la identidad `0.0.0`. A 15 dic, `11.0.10` ya pasó su edad mínima y corrige [GHSA-3924](https://github.com/advisories/GHSA-3924-r96c-gp9w), pero el mantenedor publicó [GHSA-2mvf](https://github.com/isaacs/minimatch/security/advisories/GHSA-2mvf-44v5-7m6v) contra `11.0.10` y [GHSA-49wm](https://github.com/isaacs/minimatch/security/advisories/GHSA-49wm-jrhm-7jr8) contra `11.0.11`; `11.0.12` es el primer fix conocido de los tres y aún cumple cuarentena hasta el 22 dic 2026 18:07:54 UTC. No se actualizó parcialmente ni se eludió la cuarentena. Website/lock `css-what@6.2.2` se retiró localmente; el último hosted scan antecede a esa poda. GHSA-8hwc-9vw4-p6q9 no afecta semver al pin `v0.23.6` (rango `<0.21.1`), aunque el gate runtime de `/goal gate add` sigue pendiente. |
| SBOM | Parcial: SPDX/SARIF de imagen experimental ARM64 `37002153` (328 entradas, 66 `licenseDeclared=NOASSERTION`; Scout: 18 PURLs vulnerables y 75 IDs/findings). No representa el runtime nativo ni el artefacto final; falta AMD64 actual y aprobación legal. Faltan triage restante, licencias y SBOM de runtime nativo/artefacto exacto; `UNKNOWN`/`NOASSERTION` no son aprobación legal. |
| Pruebas y compatibilidad | En `ff341a11`, suite raíz: 325 pasadas y 176 subpruebas; dos módulos de memoria/proveedor: 33 pasadas; partición determinista de la cobertura canónica: 4.893 archivos en cuatro shards sin solapes (prueba del particionador: 1 pasada). No se ejecutó completa la suite Hermes de esos 4.893 archivos; una ejecución local anterior se interrumpió por presión de memoria y no cuenta como resultado. Las particiones canónicas completas antiguas no se atribuyen a este commit. Linux/Windows de la revisión actual siguen sin validarse. La última ejecución remota `49171317444` corresponde al remoto `585b157f`, falló deps/licencias y canceló Linux AMD64; sus fallos y límites se describen en `docs/testing-and-ci.md`. No hay resultados hosted para el árbol local actual. |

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

**Seguimiento de ejecución (15 dic, HEAD `612ec813`):** la suite raíz actual pasó **331 pruebas y 180 subtests**. En la imagen ARM64 `37002153` se validaron un tool call real `zaur_test_add` (una ejecución registrada, resultado 42), JSON conforme a schema en la ruta auxiliar de Hermes y Ctrl-C durante streaming: el nonce dirigió SIGINT al proceso guest exacto, health volvió a estar sano y el chat posterior respondió `OK`. Bridge/gestor pasó 119 pruebas y 114 subtests. Evidencia: `.zaur/dev-evidence/20261215T-live-tool-json-37002153/RESULTS.md` y `.zaur/dev-evidence/20261215T-cancel-live-612ec813/RESULTS.md`. La suite Hermes canónica y CI hosted no se repitieron; la evaluación end-to-end representativa de memoria ≥90%, fallos y despliegue Linux siguen abiertos. 1C permanece abierta.

**Consulta explícita de memoria (15 dic, código local tras `1858948c`):** el resolver de solo lectura ahora puede enumerar hechos aprobados de perfil o recuperar recuerdos coincidentes por tema para preguntas naturales en español/inglés. Cinco formulaciones sobre un proyecto sintético, vista de perfil, abstención ante unknown, filtro de procedencia, separación de scope, borrado y límite de salida pasaron en 52 pruebas dirigidas; Ruff y manifiesto Hermes también pasaron. Es lexical FTS5, no semántico; no se reconstruyó imagen ni se ejecutó Ollama live con este cambio, así que no cierra el objetivo de respuesta end-to-end ≥90 %. Evidencia `.zaur/dev-evidence/20261215T-memory-recall-natural/RESULTS.md`.

**Estado:** en curso; no se declara completada. Se reconstruyó una imagen ARM64 desde el código de `ae24ac73`: `sha256:7968d681fb5dfb333c385402a88ff9334f485b22f4ede36346d87eb6d60a747b`. En un proyecto Docker sintético y aislado, Qwen real permitió alta de memoria con aprobación por digest, recuperación natural tras reinicio, borrado aprobado con ausencia en SQLite/FTS5 y abstención después de otro reinicio. Sin embargo, tres intentos naturales de actualización generaron propuestas incorrectas que se rechazaron; el ciclo completo sigue incompleto. La evaluación SQLite/FTS5 con competidores alcanza **11/12 (91,7%) Recall@1**; la miss «documento técnico» frente a «propuesta técnica» expone una limitación morfológica. Los tests dirigidos pasan 33/33, pero esto no mide exactitud end-to-end. En la imagen actual también pasaron un tool call real en perfil de calculadora, cancelación durante generación seguida de una petición correcta y la ruta auxiliar de JSON para título; esta última no es una API general de respuestas estructuradas. Se verificaron límites del contenedor, pero no aislamiento de producción. No se declara la meta de exactitud final ≥90%, CI hosted, matriz integral de fallos, suite canónica actual ni validación Linux. La Fase 2 no se ha iniciado formalmente.

En el árbol probado el 9 dic, `qwen3.5:4b` respondió a prompts sintéticos en español e inglés mediante el CLI ZAUR. El contexto efectivo fue 4096; digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, cuantización `nvfp4`, runner MLX/GPU. Un ciclo real del perfil aislado de calculadora llamó `zaur_test_add`, persistió una fila tool con `tool_call_count=1` y devolvió `42`; el modelo devolvió la solicitud en un evento Ollama intermedio y el relay la retuvo hasta validar el evento terminal. Ollama siguió en loopback, cloud-off y sin fallback. El texto se transmite en fragmentos antes del evento terminal; las llamadas a herramientas solo se exponen tras completarse y validarse.

| Criterio | Estado y evidencia |
| --- | --- |
| 1. Instalación experimental y arranque reproducible | Parcial: en la imagen ARM64 `ae24ac73`, el smoke con volumen sintético nuevo validó `hermes --version`, `start`, chat de memoria y `stop` mediante el controlador aislado. No es instalación nativa ni producción. |
| 2–3. Conexión mediante ZAUR y uso de Qwen | Superado en el perfil experimental: chat y herramienta reales ZAUR→Engine→broker fijo→Ollama con `qwen3.5:4b`, contexto reportado 4096, provider `custom`, sin fallback; evidencia de imagen `ae24ac73` en `.zaur/dev-evidence/20261215T-live-runtime-ae24ac73.md`. |
| 4. Conversaciones reales de varios turnos | Parcial: chat multivuelta y continuación de la sesión después de cancelar en inferencia se comprobaron con datos sintéticos. Falta concurrencia, desconexión y reinicios con matriz completa. |
| 5. Contexto, persistencia y sesiones independientes | En imagen `ae24ac73`: alta aprobada, recall parafraseado tras reinicio, eliminación aprobada, ausencia en tabla/FTS5 y abstención tras reinicio. Tres propuestas naturales de actualización fueron rechazadas por operación/target o texto incorrectos. La recuperación determinista en la evaluación local alcanza 11/12 Recall@1, no exactitud final. `ollama ps` observó contexto 4096; desglose efectivo por petición y meta end-to-end ≥90% pendientes. |
| 6. Respuestas estructuradas | Pasó solo la ruta auxiliar de título de Hermes con `json.loads` y JSON Schema en Ollama local. No es una API general; casos inválidos, incompletos, retry y no ejecutar herramientas antes de validar aún requieren la matriz live completa. |
| 7. Herramientas autorizadas y memoria | Tool calling real con `calculator` ejecutó `zaur_test_add` y respondió 42 en una revisión anterior. En la imagen actual, el guard de respuesta se probó con propuestas `staged`, errores y ausencia de tool result; el modelo todavía se equivoca al seleccionar target/acción en actualizaciones naturales. Perfil normal: cero schemas; no se concede autorización por texto del modelo. |
| 8–9. Sin fallback cloud y controles durante inferencia | Superado para esta ruta comprobada: provider `custom`, `fallback_model=null`, servidor Ollama loopback y contenedor `network=none`; límites observados UID 10001, rootfs RO, 4 GiB, 2 CPU, PID 128, cero puertos. No equivale a aislamiento de producción. |
| 10. Recuperación ante errores | Parcial: cancelación durante inferencia en la imagen `002bc5c4` fue seguida por una petición correcta. Un turno natural de borrado falló transitoriamente; health siguió disponible y una nueva petición completó con propuestas duplicadas. Caída Ollama/modelo, timeout, SQLite, desconexiones y recuperación coordinada siguen pendientes. La observación histórica de Ctrl-C que dejó health bloqueado sigue bajo investigación. |
| 11. Rendimiento | Muestra caliente en la imagen final: 7 deltas, primer texto 3,029 s, final 3,380 s, 564 tokens de entrada/7 de salida y 2,45 tokens/s reportados por sesión. Es una muestra, no benchmark. 65 registros de dos builds sobre el volumen sintético incluyen 19 conteos reales del runner de 2.273–2.535 tokens; no se atribuyen a perfiles individuales. |
| 12. Regresiones | En `ff341a11`: suite raíz **325 pasadas, 176 subpruebas**; memoria/proveedor **33 pasadas**. Los 4.893 archivos canónicos están repartidos exactamente una vez en cuatro shards; solo pasó la prueba del particionador, no la suite Hermes completa. La imagen `ae24ac73` ARM64 y AMD64 construyó localmente y sus smokes de artefactos/confinamiento pasaron; AMD64 fue emulado en Apple Silicon. Hosted CI, suite canónica completa y validación Linux nativa siguen pendientes. |
| 13. Comandos de operación | `install`, `start`, `health`, chat, cancelación y reinicio se probaron con runtime sintético. Se rechazó una aprobación de eliminación duplicada tras ejecutar una vez el digest original. Vencimiento, SQLite fallido y matriz completa de idempotencia siguen pendientes. |
| 14. Roadmap | Actualizado; Fase 1C sigue abierta y Fase 2 no se ha iniciado formalmente. |

Las evidencias actuales están en `.zaur/dev-evidence/20261214T-memory-resolver-output-guard.md` y `.zaur/dev-evidence/20261214T-final-live-p0/`; los registros históricos permanecen en `.zaur/dev-evidence/20261209T-session-memory-tools-streaming/`. La ejecución es experimental, no inicia formalmente la Fase 2 ni valida Linux de producción, y no sustituye auditoría integral ni validación 24/7.

## Fase 2 — Confinamiento y operación

**Objetivo:** validar usuario de servicio, sistema de archivos y red en una instalación nativa Linux aislada.

**Criterios funcionales locales para preparar ZAUR (sin iniciar formalmente esta fase):** personalidad configurable; instrucciones permanentes separadas de política; perfil y preferencias es-ES/Europe-Madrid/24h/EUR/métrico; diario de actividad separado del historial y recuerdos; recuperación natural de memoria con edición/eliminación y procedencia; listas y tareas estructuradas y persistentes; altas, consultas y cambios por lenguaje natural en español; supervivencia a reinicio; y pruebas negativas de scopes. Usar almacenamiento SQLite existente y los permisos del servidor. Estos fundamentos no habilitan cuentas reales ni jobs de fondo y no sustituyen confinamiento/operación Linux.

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
