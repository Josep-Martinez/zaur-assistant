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

- `engine/web/public/fonts-terminal/` y `engine/apps/desktop/src/fonts/` contienen seis WOFF2 JetBrains Mono (regular, bold e italic duplicados). La metadata OpenType interna identifica JetBrains Mono, versión `2.305`, copyright 2020 JetBrains Mono Project Authors y SIL Open Font License 1.1. Los hashes SHA-256 son iguales entre ambas copias: regular `f1a7a03672cdd494ce0d5543fac6e4360fe22403c6de297fdc2e55a815f7baff`, bold `08863c7964612257a90bd821e3127dc5ccb0b5046f881673a1ade5809eb21d0f`, italic `9f158b85eca345daeee01dfffa602709a905ea08b0cc60dbf6153cbbd97da08f`. La metadata y la [licencia actual del proyecto oficial](https://github.com/JetBrains/JetBrainsMono) resuelven la declaración Apache-2.0 incorrecta del CSS; el repositorio documenta que la licencia cambió de Apache-2.0 a SIL OFL 1.1 en v2.002 ([releases](https://github.com/JetBrains/JetBrainsMono/releases)). Se conserva el texto OFL 1.1 de la release oficial `v2.304` en [`docs/licenses/JetBrains-Mono-OFL-1.1.txt`](docs/licenses/JetBrains-Mono-OFL-1.1.txt), SHA-256 `30f0c136e3c88e422d0791acd97238870f9054a9729bc34cf2ff0d4ed8cac4ad`. Los binarios locales no han sido emparejados por hash con un archivo oficial de release; conservar esta limitación de procedencia. No hace falta quitarlos para la fase de infraestructura: no están en el runtime actual y se desean conservar para estudiar reutilización de UI en Fase 3. El comentario Apache-2.0 del CSS desktop se corrigió y el cambio figura en el manifiesto de procedencia.
- Los iconos, logos e ilustraciones con identidad Nous/Hermes bajo `engine/assets/`, `engine/apps/bootstrap-installer/` y `engine/website/static/img/` permanecen como parte del árbol incorporado para conservar el upstream. No se halló una concesión de marca; `engine/LICENSE` cubre el código MIT, no concede derechos sobre marcas o logos. No usarlos como identidad ZAUR. La verificación de autoría/licencia individual de imágenes, capturas y fondos sigue pendiente para cualquier paquete que pretenda redistribuirlos.
- El sidecar opcional de Photon (`engine/plugins/platforms/photon/sidecar/`) tiene un SBOM SPDX separado, pero sus dos SDK directos `@photon-ai/slack@0.2.0` y `@photon-ai/whatsapp-business@0.2.0` no declaran licencia en el lock o metadata de npm. Se inspeccionaron los tarballs identificados por el lock: el tarball Slack contiene un `proto/LICENSE` MIT aplicable a los schemas `proto/`, pero no se pudo verificar licencia para el SDK completo; el tarball WhatsApp no contiene LICENSE/NOTICE/COPYING. Mantener el sidecar desactivado y no redistribuir esos SDK hasta obtener sus licencias.
- `engine/scripts/whatsapp-bridge/package-lock.json` declara `libsignal@6.0.0` bajo GPL-3.0 y variantes de `@img/sharp-libvips@1.3.4` bajo LGPL-3.0-or-later. Son dependencias del bridge opcional, no del runtime actualmente instalado. Conservar sus avisos y revisar las obligaciones de redistribución antes de empaquetar o habilitar el bridge.
- El lock `engine/uv.lock` resuelve Daytona Analytics Client y Async `0.225.0`; sus ruedas exactas contienen LICENSE Apache-2.0. El `espeakng-loader@0.2.4` contiene wrapper MIT según su [repositorio](https://github.com/thewh1teagle/espeakng-loader), pero las ruedas fijadas también empaquetan `libespeak-ng` y datos de voz sin incluir el archivo de licencia. El [proyecto eSpeak NG](https://github.com/espeak-ng/espeak-ng) declara GPL-3.0-or-later. Esta combinación requiere revisar el alcance de las obligaciones para las ruedas que se instalen o redistribuyan; en el entorno nativo experimental observado no estaba instalado. La fuente del wheel de PyPI informa que fue publicada sin atestación de procedencia.
- Hay logos, iconos y gráficos de Nous/Hermes en Desktop, instalador y sitio web. No se halló autorización local de marca para usarlos como identidad ZAUR. No reutilizarlos como branding.
- Las skills y los archivos descargables pueden incluir recursos con licencia o atribución que no queda cubierta por `engine/LICENSE`. El inventario de documentos legales no examina semánticamente cada imagen, fuente, dataset o archivo binario.
- Hay seis inventarios SPDX 2.3 basados en locks fijados, incluyendo el package-lock opcional de Photon; véanse los [SBOM y su alcance](docs/research/sbom/README.md). No son el SBOM de la instalación final. Las licencias de 1.554 entradas Python/PNPM están como `NOASSERTION`; siete dependencias npm carecen de declaración en los locks. El lock de Nix para node-gyp también requiere inventario; los locks fijan versiones, no demuestran licencias compatibles.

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

Generar un SBOM del artefacto de distribución una vez que su contenido esté definido. La autenticidad de los archivos fuente de JetBrains Mono frente a una release concreta, el cumplimiento de los componentes GPL/LGPL que puedan instalarse, los dos SDK Photon, la licencia de imágenes individuales y las marcas siguen requiriendo decisión antes de redistribuir o activar esos componentes. El instalador local de Hermes utiliza el código de `engine/` y los locks upstream; puede descargar dependencias de Python y del sistema, pero no clona Hermes desde GitHub. El escaneo OSV-Scanner de esta revisión encontró avisos vulnerables en locks de desarrollo/UI; consultar `docs/research/sbom/README.md` y no interpretar recuentos agregados sobre el árbol como hallazgos del runtime.
