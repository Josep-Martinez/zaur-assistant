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

Después de eliminar `engine/.github/`, `engine/` contiene 28.327 archivos físicos, 28.322 rastreados presentes y 276.904.974 bytes. El manifiesto SHA-256 calculado con el mismo método sobre los archivos físicos actuales es `f547ed307bb5f5b29dd5602967cc92b102e92302b99fcd53da6fde600f86d91f`. Estos datos registran el delta local comprobable; no certifican el origen upstream.

Los manifiestos ordenan por ruta relativa POSIX. Para cada archivo incorporan la ruta, un byte NUL y el digest binario SHA-256 del contenido; luego calculan SHA-256 sobre el flujo concatenado. No incluyen permisos, propietarios, fechas ni directorios vacíos. Los 28.400 archivos físicos del manifiesto previo incluyen cinco archivos locales ignorados por el `.gitignore` de Hermes; no todos son reproducibles desde Git. Además, `engine/.coderabbit.yaml` ya estaba eliminado del working tree al tomar esta línea base, pero sigue en el objeto `HEAD`.

## Delta deliberado de ZAUR

En esta fase se elimina íntegramente `engine/.github/`: 73 archivos versionados en el objeto previo y 726.939 bytes físicos. La eliminación comprende los 48 workflows, 11 acciones compuestas y configuraciones auxiliares de GitHub inventariadas en [github-actions-audit.md](github-actions-audit.md). No se elimina código de runtime de Hermes por esta operación. `engine/.coderabbit.yaml` era un delta previo del usuario y no forma parte de las 73 eliminaciones de esta fase.

## Verificación posterior contra upstream

El 6 de diciembre de 2026 se consultó la API oficial de GitHub para el commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`. El objeto apunta al árbol `2ff79868c0292a25e97655bb836fc5d36c1839a8`; la release `v0.23.6` apunta al mismo commit corto `a6d60ed`. Se compararon recursivamente las rutas y los Git blob SHA-1 de los archivos locales con el árbol oficial. Todos los archivos restantes coinciden salvo la poda deliberada de `.github/**` y `.coderabbit.yaml`. La comparación local de modos de archivo queda automatizada por el verificador reproducible y aún no se ha ejecutado.

El commit es un objeto válido en GitHub, pero la respuesta de GitHub indicó `verification.verified=false`; no está firmada/verificada por esa fuente. Esta comprobación establece correspondencia de bytes con el árbol que GitHub publica para el SHA fijado, no acredita quién lo creó ni constituye una attestation firmada.

Los cinco archivos ignorados de la tabla de [auditoría local](hermes-local-audit.md) también coinciden con los blobs upstream; sus hashes se guardan en [`hermes-provenance.json`](hermes-provenance.json). El índice local no permite escribir `.git/index`, así que no se pudieron añadir a Git durante esta sesión. Para hacerlos reproducibles en una futura clonación hay que ejecutar desde la raíz:

```bash
git add -f -- \
  engine/apps/desktop/electron/get-windows.d.ts \
  engine/apps/desktop/src/plugins/hello-runtime/plugin.runtime.js \
  engine/skills/creative/p5js/references/export-pipeline.md \
  engine/skills/creative/p5js/scripts/export-frames.js \
  engine/website/src/data/userStories.json
```

[`scripts/verify_hermes_vendor.py`](../../scripts/verify_hermes_vendor.py) repite en otra sesión con acceso de red la comprobación completa de commit, árbol, rutas, modos y blobs. El script no pudo consultar `api.github.com` desde esta sesión porque el entorno bloquea la resolución DNS. El manifiesto de procedencia registra la fuente, SHA de commit/árbol, exclusiones deliberadas, hashes y estado de firma; esta sección conserva el resultado de la comparación ya realizada mediante el conector de GitHub.
