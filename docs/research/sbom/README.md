# Inventarios SPDX de los locks de Hermes

Generados el 6 de diciembre de 2026 a partir de los locks que están en `engine/`:

| Archivo | Entrada del lock | Registros SPDX | Alcance |
| --- | --- | ---: | --- |
| `engine-uv.lock.spdx.json` | `engine/uv.lock` | 339 | Cierre Python completo del motor, incluidos extras y variantes de plataforma |
| `pm-uv.lock.spdx.json` | `engine/pm/uv.lock` | 6 | Cierre Python del gestor de paquetes incluido |
| `hermes-pnpm-workspace.spdx.json` | `engine/pnpm-lock.yaml` | 1.212 | Dependencias del workspace PNPM |
| `hermes-website-npm.spdx.json` | `engine/website/package-lock.json` | 1.272 | Dependencias del sitio web upstream |
| `hermes-whatsapp-bridge-npm.spdx.json` | `engine/scripts/whatsapp-bridge/package-lock.json` | 165 | Dependencias del bridge WhatsApp upstream |

Los locks se inventarían por separado porque describen proyectos y entornos distintos; los recuentos se solapan y no se deben sumar como si fueran paquetes únicos del runtime ZAUR. Los dos SBOM de npm contienen licencias declaradas por sus locks para 1.430 de 1.435 dependencias; cinco quedan como `NOASSERTION`. El lock Python y el lock PNPM no guardan licencias por paquete, por lo que sus 1.554 entradas de dependencias quedan como `NOASSERTION`.

Estos documentos son inventarios de dependencias resueltas en archivos fuente, no el SBOM de una instalación concreta de Hermes ni de una distribución ZAUR. `uv.lock` incluye extras y wheels mutuamente excluyentes por plataforma; el lock PNPM cubre aplicaciones upstream que ZAUR no construye. Los locks no contienen licencias suficientes para cerrar la revisión legal. Tampoco inventarían por contenido todos los archivos no asociados a package managers, fuentes tipográficas, imágenes, marcas, datasets, paquetes del sistema operativo o artefactos obtenidos por el instalador.

`engine-uv.lock.spdx.json` y `pm-uv.lock.spdx.json` se regeneran con `python3 scripts/generate_python_lock_sbom.py`. El workspace PNPM se generó con `pnpm 12.15.0 sbom --lockfile-only --sbom-format spdx`; los inventarios npm se generaron con `npm 11.20.0 sbom --package-lock-only --sbom-format spdx` desde sus directorios de proyecto. Todos usan formato SPDX 2.3. El registro Python se creó con la biblioteca estándar y deja las licencias como `NOASSERTION`; no equivale a una clasificación jurídica.

La descripción de cada lock, la auditoría de avisos y los activos pendientes están en [THIRD_PARTY_NOTICES.md](../../../THIRD_PARTY_NOTICES.md). La revisión de vulnerabilidades de OSV-Scanner definida en CI no se ejecutó en este entorno.
