# Inventarios SPDX de los locks de Hermes

Generados el 6 y 7 de diciembre de 2026 a partir de los locks que están en `engine/`:

| Archivo | Entrada del lock | Registros SPDX | Alcance |
| --- | --- | ---: | --- |
| `engine-uv.lock.spdx.json` | `engine/uv.lock` | 339 | Cierre Python completo del motor, incluidos extras y variantes de plataforma |
| `pm-uv.lock.spdx.json` | `engine/pm/uv.lock` | 6 | Cierre Python del gestor de paquetes incluido |
| `hermes-pnpm-workspace.spdx.json` | `engine/pnpm-lock.yaml` | 1.212 | Dependencias del workspace PNPM |
| `hermes-website-npm.spdx.json` | `engine/website/package-lock.json` | 1.272 | Dependencias del sitio web upstream |
| `hermes-whatsapp-bridge-npm.spdx.json` | `engine/scripts/whatsapp-bridge/package-lock.json` | 165 | Dependencias del bridge WhatsApp upstream |
| `hermes-photon-sidecar.spdx.json` | `engine/plugins/platforms/photon/sidecar/package-lock.json` | 107 | Dependencias del sidecar Photon opcional |

Los locks se inventarían por separado porque describen proyectos y entornos distintos; los recuentos se solapan y no se deben sumar como si fueran paquetes únicos del runtime ZAUR. Los tres SBOM de npm contienen licencias declaradas por sus locks para 1.534 de 1.541 dependencias; siete quedan como `NOASSERTION` (cinco en los package-lock anteriores y dos paquetes del sidecar Photon). El lock Python y el lock PNPM no guardan licencias por paquete, por lo que sus 1.554 entradas de dependencias quedan como `NOASSERTION`.

Estos documentos son inventarios de dependencias resueltas en archivos fuente, no el SBOM de una instalación concreta de Hermes ni de una distribución ZAUR. `uv.lock` incluye extras y wheels mutuamente excluyentes por plataforma; el lock PNPM cubre aplicaciones upstream que ZAUR no construye. Los locks no contienen licencias suficientes para cerrar la revisión legal. Tampoco inventarían por contenido todos los archivos no asociados a package managers, fuentes tipográficas, imágenes, marcas, datasets, paquetes del sistema operativo o artefactos obtenidos por el instalador.

`engine-uv.lock.spdx.json` y `pm-uv.lock.spdx.json` se regeneran con `python3 scripts/generate_python_lock_sbom.py`. El workspace PNPM se generó con `pnpm 12.15.0 sbom --lockfile-only --sbom-format spdx`; los inventarios npm se generaron con `npm 11.20.0 sbom --package-lock-only --sbom-format spdx` desde sus directorios de proyecto. El sidecar Photon también está fijado como entrada separada porque es opcional y tiene otro `package-lock.json`. Todos usan formato SPDX 2.3. El registro Python se creó con la biblioteca estándar y deja las licencias como `NOASSERTION`; no equivale a una clasificación jurídica.

El lock de Nix `engine/nix/node-gyp-11-4-0-package-lock.json` también fija dependencias de build de `node-gyp` 11.4.0 (366 entradas de paquete, incluidas 270 marcadas como desarrollo en el lock). Aún no forma parte de estos SBOM versionados. El SBOM npm generado experimentalmente desde una copia temporal no cubre todas las rutas del lock; no debe usarse como sustituto hasta producir y contrastar un inventario que refleje explícitamente ese formato de build.

El SHA-256 del lock Photon usado para `hermes-photon-sidecar.spdx.json` es `040e4c1a38446bfb709d56057c8f67d52ebfc9aefb667195531985b5be614b20`. Sus dos SDK `@photon-ai/*` carecen de licencia en el package-lock y metadatos de registro: el tarball Slack solo acredita MIT para `proto/`, no para el paquete entero; el tarball WhatsApp no incorpora licencia. El sidecar está desactivado y no instalado en el runtime comprobado; resolver sus licencias es condición para redistribuir o activarlo.

La descripción de cada lock, la auditoría de avisos y los activos pendientes están en [THIRD_PARTY_NOTICES.md](../../../THIRD_PARTY_NOTICES.md) y el informe de [licencias y dependencias](../dependency-audit-2026-12-07.md). OSV-Scanner v2.7.1 se ejecutó localmente; el recorrido recursivo de locks y SBOM encontró 198 entradas advisory asociadas a 45 package versions afectados (7 críticas, 91 altas, 50 medias, 50 bajas; salida 1). Hay solapamientos entre lockfiles y SBOM, por lo que este total no mide el runtime. Los locks Nix y optional-skills no tuvieron un escaneo independiente. La ejecución local no equivale al workflow de GitHub hosted, que sigue sin ejecutarse.
