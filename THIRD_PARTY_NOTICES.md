# Avisos de terceros

## ZAUR

El código propio de ZAUR se distribuye bajo MIT; véase [LICENSE](LICENSE). ZAUR es independiente y no está respaldado por Nous Research. La licencia raíz de Hermes no concede derechos de marca sobre nombres, logos, iconos o gráficos.

## Hermes Agent

El código incorporado en `engine/` se atribuye al proyecto Nous Research y conserva [engine/LICENSE](engine/LICENSE), MIT, copyright © 2025 Nous Research. El pin declarado es Hermes Agent `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

El árbol local no conserva `.git` upstream. El 6 de diciembre de 2026 se cotejaron las rutas y el contenido contra el árbol GitHub del commit fijado; GitHub no verificó la firma. Los cinco archivos antes ignorados ya están rastreados. `python3 scripts/verify_hermes_vendor.py` pasa en macOS contra la línea base local: verifica 28.327 archivos, normaliza 44 finales CRLF según los atributos efectivos de Git y deja 0 diferencias de contenido o modo. Esta comparación no verifica criptográficamente la autoría. El [manifiesto y verificador](docs/research/hermes-vendor-baseline.md) documentan el método y sus límites.

### Licencias y avisos anidados detectados localmente

Los siguientes 20 documentos de licencia/atribución están presentes en `engine/`. Mantenerlos junto al código o material correspondiente al distribuirlo. La lista no sustituye un escaneo legal de recursos binarios ni las licencias de dependencias transitivas.

| Ruta | Licencia/atribución indicada localmente | Componente |
| --- | --- | --- |
| `engine/LICENSE` | MIT, Nous Research | Árbol Hermes |
| `engine/plugins/security-guidance/LICENSE` | Apache-2.0 | Plugin `security-guidance` |
| `engine/plugins/security-guidance/NOTICE` | Atribuye material adaptado de Anthropic, repositorio `claude-plugins-official`, subruta `plugins/security-guidance/hooks/patterns.py`, commit `0bde168`, Apache-2.0 | `patterns.py` y plugin `security-guidance` |
| `engine/plugins/hermes-achievements/LICENSE` | MIT, Hermes Achievements contributors | Plugin de logros |
| `engine/apps/desktop/src/plugins/hermes-bots/LICENSE` | MIT, Nous Research | Plugin de Desktop |
| `engine/scripts/whatsapp-bridge/PASSKEY-LICENSE` | MIT, atribución a Rajeh Taher/WhiskeySockets; describe adaptación de Baileys passkey y commits fuente | Bridge de WhatsApp |
| `engine/skills/creative/humanizer/LICENSE` | MIT, Siqi Chen | Skill Humanizer |
| `engine/skills/productivity/microsoft-office/LICENSE` | MIT, Nous Research | Skill Microsoft Office |
| `engine/skills/productivity/pdf/LICENSE` | MIT, Nous Research | Skill PDF |
| `engine/optional-skills/creative/ai-presenter-video/LICENSE` | MIT, lanshu | Skill opcional |
| `engine/optional-skills/creative/anatomy/LICENSE.txt` | MIT, Ryan | Skill opcional |
| `engine/optional-skills/creative/auteur/LICENSE` | MIT; indica port desde `agiwhitelist/auteur`, commit `9bca227df9877e60dc45d49783c8cbd885eccd9b` | Skill opcional |
| `engine/optional-skills/creative/dream-loop/LICENSE.txt` | MIT, Anshu Chimala | Skill opcional |
| `engine/optional-skills/creative/ip-as-logo/LICENSE` | MIT; indica port desde `s1dashu/ip-as-logo-skill`, commit `b1bf517c54a407452cfaca98a54668cd052f8e63` | Skill opcional |
| `engine/optional-skills/creative/mono-color/LICENSE.txt` | MIT, Yan Liu | Skill opcional |
| `engine/optional-skills/creative/pixel-art/ATTRIBUTION.md` | Atribuye código portado de `Synero/pixel-art-studio` bajo MIT | Skill opcional |
| `engine/optional-skills/creative/system-atlas/LICENSE.txt` | MIT, Harshyt Goel | Skill opcional |
| `engine/optional-skills/software-development/ast-grep/LICENSE` | MIT, Yeongyu Kim | Skill opcional |
| `engine/optional-skills/software-development/pr-lens/LICENSE.txt` | MIT, Coldtea AI | Skill opcional de revisión de PR; queda fuera del producto ZAUR |
| `engine/optional-skills/web-development/scrollcraft/LICENSE.txt` | MIT, Nate Herk | Skill opcional |

`engine/plugins/security-guidance/LICENSE` contiene Apache-2.0; no reemplazarlo por el MIT raíz. La licencia Apache contiene condiciones de redistribución, avisos y patentes. El `NOTICE` local debe acompañar el material adaptado y cualquier modificación futura debe registrarse.

### Recursos que requieren resolución antes de distribuirlos como producto

- `engine/web/public/fonts-terminal/` y `engine/apps/desktop/src/fonts/` incluyen seis archivos WOFF2 JetBrains Mono, correspondientes a tres fuentes duplicadas en dos carpetas. No son necesarios para ZAUR mientras no se reutilicen Web, Desktop o TUI de Hermes. El CSS upstream los etiqueta como Apache-2.0. El [repositorio oficial actual de JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) declara OFL-1.1 y sus [release notes](https://github.com/JetBrains/JetBrainsMono/releases) documentan un cambio desde Apache 2.0 a SIL OFL 1.1 en v2.002. El árbol no contiene un aviso OFL ni una versión/hash que permita identificar la licencia aplicable a estos binarios concretos; la inspección local tampoco obtuvo metadata legible con `fc-scan`. Mantenerlos fuera del runtime y del paquete ZAUR; resolver la redistribución del repositorio antes de publicarlo o excluirlos del árbol en una poda justificada y registrada.
- Hay logos, iconos y gráficos de Nous/Hermes en Desktop, instalador y sitio web. No se halló autorización local de marca para usarlos como identidad ZAUR. No reutilizarlos como branding.
- Las skills y los archivos descargables pueden incluir recursos con licencia o atribución que no queda cubierta por `engine/LICENSE`. El inventario de documentos legales no examina semánticamente cada imagen, fuente, dataset o archivo binario.
- Hay cinco inventarios SPDX 2.3 basados en `engine/uv.lock`, `engine/pm/uv.lock`, `engine/pnpm-lock.yaml` y los dos `package-lock.json`; véanse los [SBOM y su alcance](docs/research/sbom/README.md). No son el SBOM de la instalación final. Las licencias de 1.554 entradas Python/PNPM están como `NOASSERTION`; cinco paquetes de los package-lock npm también carecen de declaración. Los locks fijan versiones, no demuestran licencias compatibles.

## Componentes externos preparados por ZAUR

| Componente | Referencia local | Licencia/estado conocido | Uso |
| --- | --- | --- | --- |
| Ollama `v0.40.21` | `versions.env`, instalador Linux | MIT upstream; ZAUR no instala ni actualiza Ollama en macOS | Servicio local para inferencia |
| `age` `1.1.1-1ubuntu0.24.04.3` | `versions.env`, backup tool/instalador | BSD-3-Clause upstream | Cifrado de backups |
| Ubuntu 24.04 | `versions.env`, Dockerfiles | Licencias del proyecto Ubuntu y paquetes instalados | Solo desarrollo/pruebas; Docker no se usa en producción |
| `actions/checkout` v7.0.1 | `.github/workflows/quality.yml` — `3d3c42e5aac5ba805825da76410c181273ba90b1` | MIT; acción alojada, no se copia al runtime | CI, persist-credentials desactivado |
| `actions/setup-python` v7.1.0 | `.github/workflows/quality.yml` — `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | MIT; acción alojada, no se copia al runtime | Entorno Python de CI |
| `astral-sh/setup-uv` v10.4.2 | `.github/workflows/quality.yml` — `36300bab3f61b84e19f32b6bd26b7897f3c7e951` | MIT; acción alojada, no se copia al runtime | Herramientas Python fijadas |
| `docker/setup-qemu-action` v4.3.0 | `.github/workflows/quality.yml` — `1f40c72289eff860ee54a304f1438e3cff362e0a` | MIT; acción alojada, no se copia al runtime | Emulación ARM64 para build/smoke CI |
| `docker/setup-buildx-action` v4.4.1 | `.github/workflows/quality.yml` — `f87e5991a6d7451dcb8d9637bfbc97413f497069` | MIT; acción alojada, no se copia al runtime | Build Docker multiarch, sin publicación |
| `actionlint` v1.7.12 | Descarga en `quality.yml`, URL de release fijada y SHA-256 comprobado antes de ejecutar | MIT; binario temporal de CI, no se incorpora al producto | Validación de workflows |
| [ShellCheck](https://github.com/koalaman/shellcheck) `0.9.0-1` | Paquete Ubuntu 24.04 instalado solo en runner hosted | GPL-3.0; herramienta temporal de CI, no se incorpora al producto | Análisis estático de shell |
| OSV-Scanner v2.7.1 | Imagen `ghcr.io/google/osv-scanner` fijada a `sha256:a70ffffc2bfd33482953e5d6b64c6fcdb30239717a07b0f0d3ab2859ce3e4cde` | Apache-2.0; se usa temporalmente en CI, no se copia al producto | Vulnerabilidades y resumen de licencias |

Las acciones externas se pinnean con el SHA completo correspondiente al release anotado. La prueba `scripts/validate_github_policy.py` requiere aprobación explícita para cambiar esa lista. OSV-Scanner consulta OSV.dev y deps.dev; transmite metadatos de dependencias como nombre, versión y ecosistema, no el código fuente. No se envían credenciales ni datos de usuario. La imagen se ejecuta en runner hospedado de GitHub y solo monta el checkout como lectura.

Revisar el contenido exacto de avisos y generar un SBOM del artefacto de distribución una vez que su contenido esté definido. La revisión de fonts, marcas, imágenes y demás assets sigue abierta. El instalador local de Hermes utiliza el código de `engine/` y los locks upstream; puede descargar dependencias de Python y del sistema, pero no clona Hermes desde GitHub. El escaneo OSV/licencias de CI está configurado, pero no se ejecutó en esta sesión.
