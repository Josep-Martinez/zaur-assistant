# Línea base previa a la poda de CI de Hermes

**Capturada:** 6 de diciembre de 2026, antes de eliminar `engine/.github/`.

Esta ficha registra el estado local previo a la poda solicitada. Los identificadores Git describen los objetos del repositorio ZAUR en `HEAD`; no son prueba de que los archivos locales de Hermes coincidan con upstream.

| Dato | Estado previo a la poda |
| --- | --- |
| HEAD de ZAUR | `a7cdf83afb8cf36a67f4d2fe4abda9ec92801e26` |
| Objeto de árbol local `engine/` en HEAD | `e9eae3be8dd1bdc0ad8d66faf0486441c83156ab` |
| Objeto de árbol local `engine/.github/` en HEAD | `ed35b3226085163d393971be42ae455a4b972144` |
| Entradas versionadas bajo `engine/` en HEAD | 28.396 |
| Entradas versionadas bajo `engine/.github/` en HEAD | 73 |
| Archivos físicos bajo `engine/` antes de la poda | 28.400 (277.631.913 bytes) |
| Archivos físicos bajo `engine/.github/` | 73 (726.939 bytes) |
| YAML de workflows upstream | 48 |
| Symlinks bajo `engine/` | 0 |
| SHA-256 del manifiesto del contenido físico de `engine/` | `f6e34941ba87d84e8200a6b700569fb11830bbb75544cc77e827353fdc955818` |
| SHA-256 del manifiesto de `engine/.github/` | `3b2d5f0bf61facd9a8b3051bee1dcbc1f47f28267c799dbe637cba6a197f411b` |

## Estado físico después de la poda

Después de eliminar `engine/.github/`, `engine/` contiene 28.327 archivos físicos, 28.327 rastreados presentes y 276.904.974 bytes. El manifiesto SHA-256 calculado con el mismo método sobre los archivos físicos actuales es `f547ed307bb5f5b29dd5602967cc92b102e92302b99fcd53da6fde600f86d91f`. Los cinco archivos que entonces seguían ignorados se añadieron con `git add -f` y actualmente están en el índice y en `HEAD`. Estos datos registran el delta local comprobable; no certifican el origen upstream.

Los manifiestos ordenan por ruta relativa POSIX. Para cada archivo incorporan la ruta, un byte NUL y el digest binario SHA-256 del contenido; luego calculan SHA-256 sobre el flujo concatenado. No incluyen permisos, propietarios, fechas ni directorios vacíos. Los 28.400 archivos físicos del manifiesto previo incluyen cinco archivos que en ese momento estaban ignorados por el `.gitignore` de Hermes; posteriormente se añadieron al estado versionado. Además, `engine/.coderabbit.yaml` ya estaba eliminado del working tree al tomar esta línea base, pero seguía en el objeto `HEAD`.

## Delta deliberado de ZAUR

En esta fase se elimina íntegramente `engine/.github/`: 73 archivos versionados en el objeto previo y 726.939 bytes físicos. La eliminación comprende los 48 workflows, 11 acciones compuestas y configuraciones auxiliares de GitHub inventariadas en [github-actions-audit.md](github-actions-audit.md). No se elimina código de runtime de Hermes por esta operación. `engine/.coderabbit.yaml` era un delta previo del usuario y no forma parte de las 73 eliminaciones de esta fase.

## Verificación intermedia contra upstream (corte anterior al lock Nix)

La referencia oficial Git confirmó el tag anotado `v0.23.6` con objeto `da946250c0b2007b2a0b04efe51815849fa63ed3`, que se despega al commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`. El checkout remoto publicado y el archivo del commit fueron descargados solo a `/tmp/zaur-hermes-origin-audit/`; no se mezclaron con el repositorio ni se restauraron rutas eliminadas.

El cotejo final del 8 dic por objetos `git ls-tree`/blob, rutas, contenido normalizado según atributos EOL efectivos y modos pasó: 28.401 blobs upstream; 28.327 archivos cotejados; 74 exclusiones deliberadas (`.coderabbit.yaml` y 73 archivos `engine/.github/**`); 70 deltas ZAUR declarados (9 adiciones, 61 modificaciones); 44 normalizaciones CRLF; 28.336 archivos locales verificados / 277.050.806 bytes. No hubo paths faltantes/extra inesperados ni diferencias inesperadas de contenido/modo. No se hallaron gitlinks, symlinks o punteros LFS en las extracciones verificadas. Las cinco rutas antes ignoradas constan en Git y sus blobs coinciden con los del tag oficial. Un `git archive HEAD` reprodujo el conjunto versionado de `engine/`; los symlinks del `engine/.venv` vivo son ignorados y no parte del archive.

El objeto tag y el commit no llevan firma verificable. `git verify-tag refs/tags/v0.23.6` devolvió exit 1 y `error: no signature found`. La comparación demuestra correspondencia de contenido con el objeto Git publicado; no acredita identidad/autenticidad criptográfica del autor ni es una attestation firmada. Los valores, exclusiones y deltas quedan registrados en [`hermes-provenance.json`](hermes-provenance.json).

### Discrepancia de la referencia de fase 1B

El registro `/tmp/zaur-phase-1b-final.log` etiqueta su resumen con HEAD `1e0a7fd3`; la revisión posterior citó `6e73efed`. No son el mismo commit: `6e73efed` es hijo de `1e0a7fd3` en otra rama del historial disponible. El HEAD actual de esta ejecución es `59696e05` y tampoco desciende de esos commits. La comparación de árbol confirmó que el runtime de build (Dockerfiles, Compose, scripts y tests relevantes) en HEAD coincide con `6e73efed`; entre `6e73efed` y el HEAD actual solo hay diferencias en el workflow QEMU y en roadmap/testing. Por lo tanto la evidencia del build/smoke aplica a esos archivos de runtime, aunque el log original no incluyera un tree hash que permita afirmar que el artifact se produjo exactamente desde el HEAD actual. Las imágenes no se volvieron a construir solo para cambiar esa etiqueta.


## Verificación más reciente del árbol — 2026-12-08

La verificación final corresponde al branch `Fase_1C-Inferencia_local_real`, HEAD `3d724ab387a2d4b41cec21d3946ef7ce6c07b069`, tree `52857b8d2e3f6148724771aeff57b19a40f6e284`, parent `c07ccd1ce80c1619f5f4276a9e22db9d8c86f131`. Se creó un archive limpio del HEAD en directorio temporal, sin alterar checkout, venvs ni cachés.

En la continuación posterior, HEAD actual `ae6caaf6246151491de9f359dabd543ca1760797` / tree `5f526722846e510a47834d54f798f82f60a35ee3` conserva todos los archivos upstream de `engine/` y registra 3 cambios de estilo/lint adicionales en deltas ya declarados (`gateway/session_policy.py`, `tests/hermes_cli/test_zaur_plugin_policy.py`, `tests/tui_gateway/test_tui_gateway_ws.py`). El manifiesto actualiza sus SHA-256 y explica la equivalencia. `python3 scripts/verify_hermes_vendor.py` no pudo verificar ese árbol vivo: devolvió exit 1 por 32.380 rutas locales extra/ignoradas (incluye `.hermes`, `.pytest_cache`, `.ruff_cache`, `.venv`) antes de comparar los deltas. Por tanto, la verificación oficial de contenido continúa siendo la del archive limpio del HEAD anterior; la correspondencia final requiere volver a ejecutar el verificador sobre un archive limpio más esos deltas. El tag sigue sin firma verificable.

La REST API GitHub devolvió `HTTP Error 403: rate limit exceeded`; el fallback fue `git fetch --depth=1 --filter=blob:none` del commit upstream fijado y comparación de tree/blob IDs, rutas y modos desde Git. El tree oficial fue `2ff79868c0292a25e97655bb836fc5d36c1839a8`. Resultado: 28.401 blobs upstream, 28.327 archivos verificados, 74 exclusiones deliberadas, 71 deltas ZAUR (9 adiciones y 62 modificaciones), 44 normalizaciones CRLF, 28.336 archivos y 277.050.746 bytes; cero rutas ausentes/extra, cero diferencias inesperadas de contenido/modo, cero gitlinks/symlinks/LFS. El lock Nix/node-gyp está incluido y cotejado. Los cinco archivos previamente ignorados están versionados. Evidencia: `/tmp/zaur-phase1a-vendor-recheck-final-result.json` y `/tmp/zaur-phase1a-vendor-recheck-final.log`.

`git verify-tag` sigue devolviendo `error: no signature found`: el cotejo acredita correspondencia de contenido con objetos Git publicados, no identidad criptográfica del autor. La discrepancia 1e0a7fd3/6e73efed se conserva en el registro histórico anterior; los logs del build 1B no tienen tree hash y no acreditan un artefacto exacto del HEAD actual.

La validación del lock Nix se limitó a `npm ci --dry-run --ignore-scripts --no-audit --no-fund --no-progress` en directorio temporal: exit 0, simuló 366 paquetes y no creó `node_modules`. El ejecutable `nix` no está instalado; el fixed-output `npmDepsHash` y el build Nix permanecen sin validar.
