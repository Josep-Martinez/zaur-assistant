# Continuación y estado de ZAUR — 8 de diciembre de 2026

> Este encabezado y la última sección «Comprobación final posterior» contienen el estado actual. Las secciones intermedias son registros históricos, están supersedidas por el resumen más reciente y no deben usarse como instrucciones operativas vigentes; si hay contradicción, prevalece la sección con la fecha/hora posterior.

## Resolución parcial de bloqueos — 8 de diciembre de 2026, 13:54 UTC

- Snapshot inicial verificado: rama `Fase_1C-Inferencia_local_real`, HEAD `1352634b53ed96ca21d02c819cdc5a390e866788`, tree `878e5fca0d5fb956f5b0b0d1078f7a0824807054`, árbol limpio. El HEAD reportado anteriormente (`ae6caaf…`) es el padre del commit actual; no se descartó ni reescribió.
- Se configuró Ollama v0.40.21 con `~/.ollama/server.json` (`disable_ollama_cloud: true`, modo 0600). Antes de escribir se comprobó que no existía, así que no había archivo anterior que respaldar ni claves que preservar. El código oficial de [v0.40.21](https://github.com/ollama/ollama/blob/v0.40.21/envconfig/config.go) reconoce esta propiedad. El job de LaunchServices no acepta `kickstart` (error 102); el `bootout` intentado devolvió error 3 “No such process”, los PID previos luego no estaban presentes, y `open -a /Applications/Ollama.app` lanzó una instancia nueva que registró `Ollama cloud disabled: true`. Se observó `OLLAMA_NO_CLOUD=1` solo en el proceso servidor, listener IPv4 `127.0.0.1:11434`, sin listener IPv6 observado y `ollama ps` vacío.
- Inventario read-only: `qwen3.5:4b` ya estaba instalado, digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, `nvfp4`, 3.973.305.013 bytes. No se cargó ni se usó. No se descargó ningún modelo.
- La evaluación independiente confirmó que Seatbelt no establece límites RAM/PID por job y permite loopback general; `launchd NumberOfProcesses` afecta al UID. Por tanto no se habilitó `start`, `restart` ni inferencia Hermes→Ollama, y el CLI sigue fallando cerrado. No se modificaron los controles para lograr un arranque no confinado.
- Se formatearon los 13 archivos requeridos y se repitieron raíz **136/136**, Hermes locked **138/138** y telemetría (exit 0). El formato dirigido pasó; el formato global del vendor reportó 12.646 archivos y no se aplicó. Ruff check pasó. `ty check scripts` pasó dentro del entorno fijado con uv; su ejecución directa sin ese entorno falló por dos imports no resueltos.
- Se evaluó el override npm `websocket-driver@0.8.3` para el website; typecheck/build pasaron, pero npm requirió `--min-release-age=0`. El cambio se revirtió para no evadir cuarentena. Los locks finales quedan sin cambios; los 2 críticos y 32 altos atribuibles de OSV siguen pendientes. `cross-spawn` corregido no supera todavía la cuarentena PNPM al 8 dic.
- Evidencias de la ejecución: root `.zaur/dev-evidence/20261208T135416.295805Z-root-suite-post-format`, Hermes `.zaur/dev-evidence/20261208T135440.657854Z-hermes-locked-regressions-post-format`, telemetría `.zaur/dev-evidence/20261208T135539.585611Z-hermes-telemetry-regressions-post-format`, lint/formato `.zaur/dev-evidence/20261208T135604.550986Z-lint-format-ty-post-format`. Estado íntegro de 1A/1C y límites en `docs/testing-and-ci.md`.
- Fase 1A continúa parcial; Fase 1C continúa en curso. Fase 2 no iniciada. Ollama debe detenerse y comprobarse otra vez antes de finalizar esta ejecución.

## Continuación posterior — 8 de diciembre de 2026

- Código actual revisado: `/Users/josep/Projects/zaur-assistant`, branch `Fase_1C-Inferencia_local_real`, HEAD `ae6caaf6246151491de9f359dabd543ca1760797`, tree HEAD `5f526722846e510a47834d54f798f82f60a35ee3`. Se preservaron las modificaciones existentes; no se hizo reset, commit, push ni merge.
- Cambios del turno: parada administrativa de LaunchAgent de ZAUR acotada y con timeout, registro persistente sanitizado de evidencias, UV cache de builder Docker en ruta escribible, regresiones para stop/layout/evidence, correcciones Ruff/ty localizadas y actualización de hashes de tres deltas Hermes. No hubo cambios de lockfile/dependencias ni reducción de hallazgos OSV.
- Evidencia actual en `.zaur/dev-evidence/` (ignorada por Git): root 136/136 (`20261208T130847.623935Z-root-suite-current-final`); Hermes canónico locked 138/138 (`20261208T130920.845171Z-hermes-locked-regressions-current`); telemetría 116/116 (`20261208T131022.888244Z-hermes-telemetry-regressions-current`); Ruff engine/scripts/tests y ty scripts pasan. Builds/smokes ARM64 y AMD64 emulado pasan en los IDs de `docs/testing-and-ci.md`. El formato Ruff global queda con 13 archivos existentes que se negaron a reformatear en bloque.
- Verificador `scripts/verify_hermes_vendor.py` no validó el árbol vivo actual: exit 1 antes de comparar deltas, por rutas locales ignoradas en `engine/` (`.hermes`, `.pytest_cache`, `.ruff_cache`, `.venv`). La verificación contra el upstream sigue probada para el archive anterior `3d724ab`; los nuevos hashes de deltas están declarados, pero falta revalidar con archive limpio.
- Fase 1A sigue parcial: dos críticos OSV (`cross-spawn@7.0.6`, `websocket-driver@0.7.5`) y hallazgos altos siguen abiertos; no se alteraron locks por cuarentena/compatibilidad. Licencias Photon, eSpeak/WhatsApp opcionales, recursos y SBOM instalado/imagen/distribución siguen pendientes; CI hosted y Nix también.
- Fase 1C sigue parcial. No se inició ZAUR ni se hizo inferencia actual porque el servidor Ollama GUI reportó `OLLAMA_NO_CLOUD=0`; el listener observado era `127.0.0.1:11434`, sin modelos cargados. `start`/`restart` siguen fallando cerrados; `stop` ahora limita bootout al LaunchAgent exacto, propaga errores y timeoutea, pero no detiene gateways manuales. Tool calling, memoria semántica y schema server-side continúan sin validación live.
- Ollama está activo al inicio de esta continuación y debe pararse/validarse antes de entregar. `ollama ps` estaba vacío. No hay runtime ZAUR iniciado. Mantener la Fase 2 sin iniciar.
- Nota de toolchain: una primera llamada `uv run` capturada bajo HOME temporal apuntó el Python de `engine/.venv` al intérprete descargado dentro de la carpeta efímera. Se reconstruyó el entorno mediante `uv sync --locked --group dev --no-install-project` con `/Users/josep/.local/share/uv/python/cpython-3.14-macos-aarch64-none/bin/python3.14` explícito; la restauración pasó y las posteriores validaciones Ruff/ty/root/Hermes/telemetría pasaron.

## Identidad y cambios preservados

- Repositorio: `/Users/josep/Projects/zaur-assistant`. Rama `Fase_1C-Inferencia_local_real`. HEAD `3d724ab387a2d4b41cec21d3946ef7ce6c07b069`; tree `52857b8d2e3f6148724771aeff57b19a40f6e284`.
- No se ejecutó reset, checkout destructivo, commit, push ni merge en esta continuación. Hay modificaciones locales de documentación y el CSV OSV actualizado; se conservan. Se observó un commit local existente durante la pausa (`3d724ab`, autor Josep-Martinez); no fue creado ni alterado por esta continuación.
- Fase 1A parcial, Fase 1B completada para infraestructura de desarrollo, Fase 1C parcial. Fase 2 no iniciada.

## Verificaciones completadas tras la pausa

### Procedencia Hermes

Se cotejó el archive limpio de HEAD con objetos Git oficiales fijados: commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`. Resultado: 28.401 blobs upstream; 28.327 archivos verificados; 74 exclusiones deliberadas; 71 deltas ZAUR (9 adiciones, 62 modificaciones); 44 normalizaciones CRLF; 28.336 archivos y 277.050.746 bytes; cero diferencias inesperadas de rutas, contenido o modos; cero gitlinks, symlinks o LFS en las extracciones; los cinco archivos antes ignorados están rastreados. Evidencia: `/tmp/zaur-phase1a-vendor-recheck-final-result.json` y `/tmp/zaur-phase1a-vendor-recheck-final.log`. GitHub REST devolvió 403 por rate limit; `git fetch` parcial permitió verificar tree y blobs. `git verify-tag` devolvió literalmente `error: no signature found`, así que no hay autenticación criptográfica del autor.

### OSV y dependencias

Se descargó OSV-Scanner v2.7.1 arm64 temporalmente y se comprobó su SHA-256 oficial `b22c02877a811c8f78956e8643efa554932b7378f590d13f8e97d4e9448a29f3`. Escaneo recursivo actual de locks/SBOM: exit 1 por hallazgos; 164 ocurrencias en 6 entradas. Tras unificar alias GHSA/PYSEC y duplicados: 67 filas advisory/paquete, 60 IDs canónicos, 16 package@version; severidad por ID: 2 críticas, 33 altas, 20 moderadas, 5 bajas. Diez filas son el editable local falso por identidad `hermes-agent==0.0.0`; quedan 57 filas atribuibles (50 IDs, 15 package@version: 2 críticas, 32 altas, 15 moderadas, 1 baja). Los 60 IDs dieron HTTP 200 e ID coincidente en la API oficial OSV. Los dos críticos pendientes son `cross-spawn@7.0.6` y `websocket-driver@0.7.5`. El scan cubre locks/SBOM, no demuestra instalación o alcanzabilidad en runtime. JSON: `/tmp/zaur-phase1a1c-close-osv-final.json`; verificación: `/tmp/zaur-phase1a1c-close-osv-final-official-verification.json`; CSV regenerado en `docs/research/osv-unique-findings-2026-12-08.csv` (67 filas). Log/exit: `/tmp/zaur-phase1a1c-close-osv-final.log`, `.stderr.log`, `.exit`.

El lock Nix `node-gyp` fija las correcciones `js-yaml 4.3.2` y `brace-expansion 1.1.20/2.1.6/5.0.11`; SPDX 2.3 actualizado: 344 registros. Su lock SHA-256 es `24b888c05143bc04f4754969afcf5f2d7794aa8caf3e6c1f14a80e750a3d4ff3`; SBOM SHA-256 `7056b5f92f33e150a93f56b73237ac0b65c5f45a31c1127535f691f10e8447a4`. `npm ci --dry-run --ignore-scripts --no-audit --no-fund --no-progress` pasó, simulando 366 paquetes, sin crear `node_modules`. `nix` no está instalado; el fixed-output `npmDepsHash` y build Nix siguen pendientes.

### Pruebas que se pueden reutilizar

Resultados que se habían comunicado antes de la reanudación: raíz 113/113, Hermes 138/138, telemetría 116/116, memoria 67/67, prompt/workspace 127 pasadas/0 fallos/1 skip; `uv lock --check`, PNPM frozen lock, website npm lock-only y `validate_github_policy.py` reportados como pasados; actionlint temporal reportado como pasado. Al reanudar faltan los logs `/tmp/zaur-phase1a1c-close-*-final*.log` y `/tmp/zaur-phase1a1c-close-final-evidence.json`; esos resultados no se repitieron y no se presentan como evidencia recuperable. ShellCheck no disponible; hosted CI no ejecutado. La prueba masiva estimada de 35.715 se interrumpió al 13,7% por recursos; no está aprobada. No se repitió inferencia en este árbol.

## Bloqueos de 1A/1C

- Inferencia real del modelo ya se había logrado históricamente, pero no se repitió tras cambios actuales. El servicio Ollama observado tenía `OLLAMA_NO_CLOUD=0`; por seguridad no se lanzó ZAUR ni se hizo inferencia. `start/restart` fallan cerrados con exit 65 y `--enable-launchd` con exit 17.
- `scripts/macos/zaur`: `start`/`restart` exit 65; `--enable-launchd` y generador de LaunchAgent exit 17. `stop` solo intenta `launchctl bootout` y traga errores; no detiene gateways iniciados manualmente. `health`/`chat` dependen de gateway ya levantado. Seatbelt previo no impone límites suficientes de RAM/procesos y permite loopback general. No iniciar ZAUR hasta resolver un wrapper con confinamiento, entorno/rutas verificadas e identidad de proceso. Además faltan tool calling inocuo, memoria de largo plazo recuperable, esquemas server-side y pruebas completas de recuperación/rendimiento sobre cliente actual. No afirmar completada Fase 1C.
- La Fase 1A sigue bloqueada por licencias/procedencia de recursos, SDK Photon, GPL/LGPL opcionales, inventario de paquetes instalados/artefactos, build Nix, CI hosted y autenticidad firmada. Los SBOM actuales representan locks, no artefactos distribuidos. No afirmar redistribución jurídicamente aprobada.
- La instalación experimental en archive limpio fue previamente ejecutada; los resultados históricos se conservan abajo. La prueba actual `npm ci --dry-run` es de lock, no build Nix.

## CIERRE DEL ENTORNO

Ollama `0.40.21` y el job de LaunchServices se detuvieron temporalmente con `launchctl bootout gui/501/application.com.electron.ollama.38369002.38369008` (sin cambiar inicio permanente). Antes del cierre `ollama ps` estaba vacío. Verificación posterior y tras pausa: sin aplicación/proceso Ollama, sin job conocido y sin listeners en puertos `11434`, `8765`, `8000`, `3000` IPv4/IPv6 loopback. `osascript` para quit devolvió `Cancelado por el usuario (-128)` y `System Events` fue denegado (error 1002), por eso se usó `bootout` temporal. Docker no se inició; no hay contenedores ZAUR creados. No se arrancó Engine, gateway, relay ni simuladores. Se dejó intacto un proceso Antigravity ajeno al proyecto. Confirmar de nuevo procesos/puertos al reanudar; no se puede prometer que LaunchServices no vuelva a relanzar Ollama más tarde.

Los registros que el usuario mencionó por nombre no están todos disponibles: faltan `/tmp/zaur-phase-1c-final.log`, `/tmp/zaur-phase1c-cleanup.log` y `/tmp/zaur-phase1a-vendor-recheck.log`; sí están los `*-final` indicados arriba. No había archivos que coincidieran con `/tmp/zaur-phase1a-osv-*.log`; el scan actual está en `zaur-phase1a1c-close-osv-final.*`.

## Próximos pasos al continuar

1. Confirmar de nuevo estado de Ollama/procesos/puertos; conservarlo detenido mientras `OLLAMA_NO_CLOUD=1` del servidor no esté probado.
2. Resolver lifecycle confinado macOS sin habilitar arranque inseguro; si no hay confinement aceptable, documentar bloqueo y no inferir.
3. Completar pruebas runtime de Fase 1C: real Qwen solo bajo configuración cloud-off efectiva, tool calling inocuo y allowlist de pruebas, memoria/sesión, schemas, recuperación, concurrencia acotada y mediciones.
4. Resolver advisories críticos/altos conforme a la cuarentena y compatibilidad; verificar instalación/rutas y regenerar SBOM exacto de runtime cuando exista un entorno reproducible. No recalcular `npmDepsHash` sin Nix ni inventar un valor.
5. Completar licencias/atribuciones y CI local; solicitar autorización específica antes de publicar para ejecutar CI remoto. Mantener Fase 2 sin iniciar.
6. Actualizar roadmap, risk register, ADR, SBOM y esta nota con evidencias; no commit/push/merge salvo instrucción explícita.

---

# Continuación ZAUR — estado al pausar, 2026-12-08

## Instrucción para reanudar

Continuar desde este estado; no reiniciar fases ni descartar cambios. Revisar primero `AGENTS.md`, skills ZAUR relevantes, `git status`, este handoff y `docs/testing-and-ci.md`. No hacer commit, push ni merge. No iniciar la Fase 2. Al terminar el trabajo futuro, volver a cerrar y comprobar todos los servicios.

## Repositorio

- Ruta: `/Users/josep/Projects/zaur-assistant`.
- Rama: `Fase_1C-Inferencia_local_real`.
- HEAD al inicio: `c07ccd1ce80c1619f5f4276a9e22db9d8c86f131`, árbol `1fb63f6d64f085fc4970045e2ebc863928b0ac67`.
- Durante la pausa apareció HEAD `3d724ab387a2d4b41cec21d3946ef7ce6c07b069`, árbol `52857b8d2e3f6148724771aeff57b19a40f6e284`, padre c07ccd1. `git log` indica autor `Josep-Martinez <josepmartinezboix1411@gmail.com>`, hora `2026-12-08T01:18:12+01:00`, mensaje `test: add hermes cli test suite to github actions workflow and update documentation`. Yo no ejecuté `git commit`; no revertir ni resetear. El commit contiene los cambios de código/dependencias y auditoría que estaban en el árbol de trabajo.
- El checkout estaba limpio al iniciar esta ejecución. Tras ese commit solo quedan cambios documentales locales y este handoff; verificar `git status` al reanudar.
- Fase 1B sigue completada para infraestructura de desarrollo. Fase 1A sigue parcial. Fase 1C sigue en curso. Fase 2 no se ha iniciado.

## Trabajo realizado

### Código y dependencias

- `engine/agent/system_prompt.py`: canonicaliza alias de rutas de workspace para que `/var/tmp` y `/private/var/tmp` no provoquen una reconstrucción inesperada del prompt tras compactar.
- `engine/tools/memory_tool.py`: falla cerrada si el gate nativo de aprobación de escritura no se puede importar; no registra contenido de memoria.
- `scripts/macos/write-launch-agent.py`: el registro de LaunchAgent sigue fallando cerrado (exit 65) hasta disponer de launcher confinado. Se amplió la prueba para comprobar que no crea archivos.
- Corregidos pins de la skill DCF; `engine/uv.lock` actualiza `filelock` 4.2.6→4.3.3 y `semver` 3.1.0→3.2.0.
- Actualizaciones lock-only de PNPM, website y bridge opcional: `dompurify`, `http-proxy-middleware`, `react-router` y `ws`. No se hizo build/typecheck del frontend; `react-router` es una actualización aún sin validar.
- Último cambio antes de pausar: lock Nix/node-gyp regenerado con npm 11.20.0 en copia temporal, sin scripts ni instalación. Versiones: `js-yaml` 4.3.1→4.3.2; `brace-expansion` 1.1.18→1.1.20, 2.1.4→2.1.6 y 5.0.9→5.0.11. Releases consultadas en npm: 2026-08-26 y 2026-09-14, respectivamente. Faltan `npm ci --dry-run`/validación del lock y build Nix.
- SBOM Nix/node-gyp SPDX 2.3 regenerado: 344 paquetes. Lock SHA-256 `24b888c05143bc04f4754969afcf5f2d7794aa8caf3e6c1f14a80e750a3d4ff3`; SBOM SHA-256 `7056b5f92f33e150a93f56b73237ac0b65c5f45a31c1127535f691f10e8447a4`.
- El manifiesto de procedencia incluye el delta nuevo `engine/nix/node-gyp-11-4-0-package-lock.json`, con blob upstream `4fde9f730ea581eb034f9b0387ac7558b9af8e06`, SHA local `24b888c05143bc04f4754969afcf5f2d7794aa8caf3e6c1f14a80e750a3d4ff3`; ahora declara 71 deltas. **No se ha vuelto a ejecutar el verificador después de este delta**; `latest_git_object_verification` aún conserva los datos previos (70 deltas, 61 modificaciones, 277.050.806 bytes). Regenerar esos resultados antes de afirmar correspondencia final.

### Pruebas y auditorías

- Suite raíz: 113/113, exit 0. Log `/tmp/zaur-phase1a1c-close-root-final2.log`.
- Runner canónico prompt/workspace: 127 pasadas, 0 fallos, 1 skip de plataforma. Log `/tmp/zaur-phase1a1c-close-engine-prompt-final.log`.
- Regresiones Hermes locked/MCP/cron/RPC/WebSocket/plugins: 138/138. Log `/tmp/zaur-phase1a1c-close-hermes-final-current.log`.
- Telemetría: 116/116. Log `/tmp/zaur-phase1a1c-close-telemetry-final-current.log`.
- Escrituras de memoria: 67/67. Log `/tmp/zaur-phase1a1c-close-memory-final.log`.
- `uv lock --check`: exit 0. PNPM frozen lock validation: exit 0 (`/tmp/zaur-phase1a1c-close-pnpm-frozen-final.log`). Website npm lock-only validó `up to date` (`/tmp/zaur-phase1a1c-close-website-lock-final.log`).
- `python3 scripts/validate_github_policy.py`: exit 0. `actionlint` 1.7.12 temporal verificado pasó antes; la invocación PATH `actionlint .github/workflows/quality.yml` en la última comprobación devolvió 127 porque no está instalado globalmente. `git diff --check`: exit 0. ShellCheck no disponible. GitHub Actions hosted no se ejecutó.
- Un intento de ejecutar todos los directorios de pruebas descubriría ~35.715 tests y se interrumpió al 13,7 % por recursos; no está aprobado. Los tres fallos reproducibles del test de compactación se corrigieron y el subset de 127 pasó.
- OSV-Scanner 2.7.1 previo al último lock Nix: 74 tuplas/63 IDs/17 package-version; 10 tuplas placeholder `hermes-agent==0.0.0`, 64 atribuibles/53 IDs/16 package-version; 2 críticas, 39 altas, 21 moderadas, 2 bajas. 63/63 IDs se cotejaron con API OSV. JSON `/tmp/zaur-phase1a1c-close-osv-recursive-updated.json`; CSV `docs/research/osv-unique-findings-2026-12-08.csv`; comprobación oficial `/tmp/zaur-phase1a1c-close-osv-official-verification.json`. **Repetir scan y regenerar CSV después del lock Nix**; las cifras y disposiciones actuales del CSV son anteriores a la actualización.
- La verificación oficial anterior a ese lock encontró 28.327 archivos upstream, 74 exclusiones, 70 deltas (9 adiciones/61 modificaciones), 44 EOL, 28.336 archivos/277.050.806 bytes y cero diferencias inesperadas. Resultado `/tmp/zaur-phase1a-vendor-final-result.json`, log `/tmp/zaur-phase1a-vendor-final.log`. Se verificó el blob upstream del nuevo lock mediante fetch parcial Git; la firma sigue sin verificarse (`git verify-tag`: `error: no signature found`). Usar el fallback Git/árbol limpio documentado en `docs/research/hermes-vendor-baseline.md`; GitHub REST había devuelto `HTTP Error 403: rate limit exceeded`.
- Errores conocidos del toolchain: un intento anterior de `rm -rf` fue rechazado por la política del ejecutor con `rm -f style commands are not permitted. Use a safer approach`; se usó `TemporaryDirectory` de Python para los binarios/artifacts temporales. No intentar eludir la política.

### Inferencia, runtime y riesgos

- Esta ejecución no inició ZAUR ni hizo inferencia real. Evidencia histórica de Hermes→Ollama→`qwen3.5:4b` y rendimiento del 7 dic está en `/tmp/zaur-phase-1c-final.log`; no corresponde exactamente al cliente actual ni al árbol actual. No usarla como cierre de 1C.
- El intento de instalación/arranque nativo sigue fallando cerrado: `start`/`restart` exit 65 y `--enable-launchd` exit 17. No se arrancó un gateway manual ni se probaron memoria larga, tool calling, schemas server-side o recuperación real.
- Ollama era `0.40.21`. `qwen3.5:4b`: digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, runner MLX, `nvfp4`, 3.973.305.013 bytes. También aparece instalado `qwen2.5:3b`; no se usó y no se borró. `ollama ps` estaba vacío. Se comprobó el proceso server sin imprimir su entorno completo: `OLLAMA_NO_CLOUD=0`, así que no estaba desactivado en el servidor. Listener observado solo en `127.0.0.1:11434`; IPv6 loopback rechazó conexión.
- El escaneo previo mostró dos críticos pendientes (`cross-spawn@7.0.6`, `websocket-driver@0.7.5`) y otras altas. Triage independiente recomendó no forzar sus fixes: `cross-spawn` requiere versión publicada hace menos de 14 días al corte y build UI pendiente; `websocket-driver` requiere actualizar fuera del rango declarado por consumidor y probar compatibilidad. Verificar los resultados posteriores al scan nuevo.
- Licencias pendientes: dos SDK Photon sin licencia raíz, wheel `espeakng-loader` con lib/datos GPL sin aviso en el wheel, bridge WhatsApp GPL/LGPL/no oficial, procedencia exacta de WOFF2, imágenes/marcas y componentes NOASSERTION. No declarar redistribución aprobada.

## Cierre realizado al pausar

- `ollama ps` confirmó ningún modelo cargado antes del cierre.
- El intento oficial `osascript -e 'tell application "Ollama" to quit'` devolvió exit 1 y `Cancelado por el usuario (-128)`. El intento de atajo UI por `System Events` fue denegado con error 1002 (`osascript no tiene permiso para enviar pulsaciones de teclas`).
- Se descargó temporalmente el job de LaunchServices observado usando `launchctl bootout gui/501/application.com.electron.ollama.38369002.38369008` (exit 0; no se usó `launchctl disable`). La verificación posterior no encontró procesos `/Applications/Ollama.app/Contents`, label de Ollama ni listeners en `127.0.0.1:11434` o `[::1]:11434`.
- Docker no se inició durante esta revisión; el daemon no estaba disponible en comprobaciones previas. Ningún contenedor/build de ZAUR quedó activo.
- Los comandos/testes temporales ejecutados terminaron. Agentes de auditoría finalizaron; confirmar con `collaboration.list_agents` al reanudar.
- Repetir dos comprobaciones del proceso/puerto tras una pausa breve para detectar relanzamiento. No modificar permanentemente el inicio automático.

## Próximos pasos, en orden

1. Repetir verificación completa de procedencia sobre archive limpio más deltas actuales; actualizar hashes/estadísticas del manifiesto, ADR, `hermes-vendor-baseline.md`, `hermes-local-audit.md`, roadmap y README.
2. Ejecutar `npm ci --dry-run --ignore-scripts --no-audit --no-fund` en un directorio temporal para el lock Nix; comprobar si Nix está ya disponible y validar sin descargas/build innecesarios. No marcar compatibilidad si no se ejecuta build pertinente.
3. Volver a ejecutar OSV-Scanner v2.7.1 sobre locks/SBOM actuales, deduplicar, verificar IDs nuevos en OSV oficial, actualizar CSV, SBOM README, risk register, roadmap, `THIRD_PARTY_NOTICES.md` y cifras de hallazgos.
4. Revalidar locks y pruebas afectadas (PNPM/npm/uv, suite raíz, memoria, Hermes, telemetría y prompt/workspace); no ejecutar inferencia hasta lanzar Ollama con `OLLAMA_NO_CLOUD=1` explícito y disponer de confinamiento nativo aceptable.
5. Mantener el estado de Fase 1A y 1C parcial mientras falten licencia/CI/SBOM exacto y los criterios runtime de 1C. No iniciar Fase 2.
6. Al terminar, descargar modelos de memoria, detener Ollama/ZAUR, verificar dos veces procesos y puertos, y dejar el Mac en reposo.

No se hizo commit, push, merge, descarga de modelos, cambio de configuración permanente del sistema ni build Docker en esta ejecución.

## Cierre de la continuación posterior — 8 dic 2026

Esta sección supersede únicamente las notas de servicio de la reanudación anterior; las secciones previas permanecen como historial.

- Antes de detener Ollama, `ollama ps` mostró la tabla vacía. Proceso observado PID 74072, listener solo IPv4 `127.0.0.1:11434`; no se inició inferencia.
- Primer `launchctl bootout` exit 0 relanzó Ollama inmediatamente. `launchctl disable` temporal del label exacto `application.com.electron.ollama.38369002.38369008` y `bootout` salieron 0. Después `launchctl enable` restauró el estado predeterminado/habilitado original (exit 0). Primera verificación posterior 5 s: no hay proceso Ollama, job visible ni listener en 11434. Segunda comprobación tras 10 s registrada en `.zaur/dev-evidence/20261208T132357.672852Z-final-environment-closure`: procesos Ollama/Docker target ninguno, job ausente, listeners TCP 11434/8765/8000/3000/2375/2376 ninguno. Esta operación fue reversible; el estado original habilitado quedó restaurado.
- ZAUR Engine/gateway/relay/simuladores no se iniciaron. No hay contenedores ZAUR; se conservaron imágenes. Docker Desktop estaba abierto al comenzar; el subcomando `docker desktop stop` no existe (exit 1). El cierre GUI oficial `osascript -e 'tell application "Docker Desktop" to quit'` salió 0; después no había procesos `/Applications/Docker.app/Contents` y el daemon no respondía. No quedaron contenedores activos.
- Runs persistentes: raíz 136/136 (`20261208T130847.623935Z-root-suite-current-final`), Hermes locked 138/138 (`20261208T130920.845171Z-hermes-locked-regressions-current`), telemetría 116/116 (`20261208T131022.888244Z-hermes-telemetry-regressions-current`), lint Ruff de engine/scripts/tests y ty scripts pasan. Formato global Ruff falla en 13 archivos existentes; actionlint/ShellCheck no disponibles.
- Las suites/builds no cierran 1C: no hubo inferencia actual porque el servidor informaba `OLLAMA_NO_CLOUD=0`; `start`/`restart` siguen fallando cerrados, `stop` no gestiona gateways manuales, tool calling/memoria/schema server-side siguen pendientes.
- Fase 1A continúa parcial: OSV mantiene 2 críticas y 32 altas atribuibles; no se modificaron locks ni se redujeron avisos. Licencias, SBOM instalado/imagen/distribución, Nix y CI hosted siguen pendientes.
- HEAD sigue `ae6caaf6246151491de9f359dabd543ca1760797`; tree HEAD `5f526722846e510a47834d54f798f82f60a35ee3`. Sin commit, push, merge, reset ni descarte de cambios. Fase 2 no iniciada.
## Resolución de bloqueos — 8 dic 2026, 14:45 UTC

- Estado verificado: branch `Fase_1C-Inferencia_local_real`, HEAD `1352634b53ed96ca21d02c819cdc5a390e866788`, tree `878e5fca0d5fb956f5b0b0d1078f7a0824807054`, con cambios locales no committeados preservados.
- Cotejo de procedencia en `git archive HEAD` limpio, con el verificador de trabajo: **PASS**, 28.327 archivos upstream, 74 exclusiones, 71 deltas declarados, 44 normalizaciones CRLF, 28.336 archivos y 277.050.657 bytes; 0 diferencias inesperadas. Evidencia `.zaur/dev-evidence/20261208T142700Z-hermes-clean-archive-verification/verify-retry.log`. El checkout vivo conserva 74.978 rutas locales ignoradas; no se borraron.
- El payload de ejecución ahora excluye únicamente `plugins/platforms/photon` y `scripts/whatsapp-bridge` además de sus filtros previos. Sus fuentes/locks/tests continúan en `engine/`. La imagen ARM64 staged pasó de 11.851 a 11.812 archivos. eSpeak no está instalado en las imágenes probadas. Build/smoke ARM64: `20261208T142000Z-compose-build-arm64-payload-policy/` y `20261208T142100Z-compose-smoke-arm64-payload-policy/`. Build/smoke AMD64 QEMU: `20261208T143200Z-compose-build-amd64-emulated-payload-policy/` y `20261208T143500Z-compose-smoke-amd64-emulated-payload-policy/`. No equivale a AMD64 físico.
- Suites del árbol actual: raíz 136/136; Hermes locked 138/138; telemetría 116/116. Evidencias finales `.zaur/dev-evidence/20261208T143043.091158Z-root-suite-final-all-changes`, `20261208T142243.105256Z-hermes-locked-regressions-final` y `20261208T142243.105254Z-hermes-telemetry-regressions-final`. Ruff check/formato 14 archivos, ty, actionlint y ShellCheck 0.9.0 pasan; política/secrets/diffcheck final pasan. GitHub hosted pendiente.
- Se identificaron advisories exactos: cross-spawn@7.0.6 necesita >=7.1.1 para cerrar 3 avisos; release-age PNPM de 14 días permite esa actualización desde 12 dic 23:09:49 UTC. websocket-driver@0.7.5 necesita 0.8.3 para cerrar 8 avisos; `.npmrc` del website impone min-release-age=14 hasta 15 dic 19:39:02 UTC. `npm install --package-lock-only` con un override de prueba devolvió `ETARGET`; se retiró el override y no se cambió manifest/lock. Luego dos `npm ci --ignore-scripts` restauraron los 1.383 paquetes del lock y `npm ls` confirmó ambas versiones en el árbol de desarrollo website. Las dos ejecuciones reportaron 22 y 23 avisos; `npm audit --json` actual exit 1 cuenta 23 (3 moderadas, 18 altas y 2 críticas). El SBOM SPDX instalado y el JSON de audit están en `20261208T144300Z-website-lock-restoration/`. No bajar ni excluir la cuarentena. Reintentar tras el umbral y probar compatibilidad SockJS antes de override.
- Siete SPDX previos son inventarios de locks; ahora también hay SBOM SPDX 2.3 local de la imagen AMD64 emulada (1.728 package records, hash `db3d16aeaaffe00a1b66c709761e7b334c279f07a94735a4b2193acd042642e8`) y del website instalado (1.272 records). Falta SBOM del venv macOS/distribución multiarch. La imagen no incluye Photon, bridge WhatsApp, sus dependencias de Node ni eSpeak; esas fuentes siguen en el repositorio y presentan incertidumbres de redistribución. No cerrar Fase 1A legal.
- Ollama: configuración persistente autorizada `~/.ollama/server.json` mode 0600, `disable_ollama_cloud: true`; proceso reiniciado y log confirmó cloud off. qwen3.5:4b digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, `nvfp4`; sin inferencia ni modelo cargado. No arrancar ZAUR: el confinamiento macOS por tarea sigue insuficiente, start/restart denegados cerrados. Tool calling, memoria semántica y esquemas server-side siguen pendientes.
- CIERRE completado y comprobado dos veces (`20261208T143800Z-environment-closure/final-check-3.log` y `final-check-4.log`, 10 s entre ambas). `ollama ps` estaba vacío antes de parar; después devuelve error de conexión porque no hay servidor. No quedan proceso Ollama, job cargado ni listeners TCP 11434/IPv6; 8765/8000 tampoco escuchan. La app rechazó `osascript quit` con error `-128`; al restaurar la habilitación, LaunchServices la relanzó y eso quedó registrado en `final-check-1/2.log`. Se detuvo de nuevo con `launchctl disable` y `bootout` del label exacto (ambos exit 0); el job se mantiene deshabilitado temporalmente durante esta sesión para impedir el relanzamiento. Para restaurar el estado habilitado original al querer usar Ollama: `launchctl enable gui/501/application.com.electron.ollama.38369002.38369008`; no se modificó ningún plist.
- Docker Desktop salió mediante Apple Events (exit 0); su daemon y la app están detenidos y no quedan contenedores/redes/volúmenes de smoke. El proceso Docker Agent preexistente PID 22763 sobrevivió a la salida GUI; tras verificar que pertenecía a `/Applications/Docker.app`, se le envió SIGTERM dirigido. Solo aparece el job `com.docker.helper` con PID `-` (no proceso activo). Las imágenes útiles se conservaron. ZAUR/gateway/relay nunca se arrancaron.
- No se apagó el Mac. Todos los subagentes terminaron. Fase 2 no iniciada.

## Comprobación final posterior — 8 dic 2026, 14:54 UTC

- Después de los cambios documentales se comprobó dos veces, con 10 s entre consultas, que no hay procesos Ollama ni Docker Desktop, ni listeners en 11434, 8765 o 8000. `ollama ps` y `docker ps` devuelven exit 1 por falta de servidor/daemon; el socket Docker no existe. El job de LaunchServices de Ollama sigue temporalmente `disabled`. Log: `.zaur/dev-evidence/20261208T145500Z-final-environment-closure/closure-checks.log`.
- `validate_github_policy.py`, `check_secrets.py` y `git diff --check` pasaron después de las últimas modificaciones documentales, con evidencias en `.zaur/dev-evidence/20261208T145324.250749Z-final-secret-scan-post-doc-update/`, `20261208T145324.251226Z-final-policy-post-doc-update/` y `20261208T145324.251837Z-final-diff-check-post-doc-update/`.
- Se repitió el verificador de procedencia en el checkout vivo; sigue fallando por 74.975 rutas ignoradas bajo `engine/` (incluye `.hermes`, caches y `.venv`). Inventario exacto: `.zaur/dev-evidence/20261208T145800Z-hermes-ignored-inventory-final/ignored-paths.txt`, SHA-256 `ee5bcad27d2c7dc538cd05affcafd146fd859303df310f9aecd79574aae9ce46`. No se eliminó ninguna. El resultado exitoso corresponde al `git archive HEAD` limpio de `20261208T142700Z-hermes-clean-archive-verification/verify-retry.log`, no al checkout con basura ignorada.
