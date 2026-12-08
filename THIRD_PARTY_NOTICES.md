# Avisos de terceros

## ZAUR

El código propio de ZAUR se distribuye bajo MIT; véase [LICENSE](LICENSE). ZAUR es independiente y no está respaldado por Nous Research. La licencia raíz de Hermes no concede derechos de marca sobre nombres, logos, iconos o gráficos.

## Hermes Agent

El código incorporado en `engine/` se atribuye al proyecto Nous Research y conserva [engine/LICENSE](engine/LICENSE), MIT, copyright © 2025 Nous Research. El pin declarado es Hermes Agent `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

El árbol local no conserva `.git` upstream. La verificación histórica del HEAD `3d724ab387a2d4b41cec21d3946ef7ce6c07b069` (tree `52857b8d2e3f6148724771aeff57b19a40f6e284`) fue supersedida por el cotejo del archive limpio del HEAD probado actual `1352634b53ed96ca21d02c819cdc5a390e866788` (tree `878e5fca0d5fb956f5b0b0d1078f7a0824807054`): 28.327 archivos upstream, 74 exclusiones, 71 deltas ZAUR (9 adiciones/62 modificaciones), 44 normalizaciones CRLF y 28.336 archivos / 277.050.657 bytes, sin diferencias inesperadas. El checkout vivo conserva 74.975 rutas ignoradas bajo `engine/` y no se limpiaron; la comprobación satisfactoria se hizo sobre el archive limpio. Los cinco archivos previamente ignorados están rastreados. REST API GitHub respondió 403 por rate limit; un fetch Git parcial permitió comprobar tree/blobs. La firma del tag/commit no es verificable (`error: no signature found`), por lo que la correspondencia no autentica criptográficamente al autor. El [manifiesto y verificador](docs/research/hermes-vendor-baseline.md) documentan el método y sus límites.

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
- `engine/scripts/whatsapp-bridge/package-lock.json` declara `libsignal@6.0.0` bajo GPL-3.0 y variantes de `@img/sharp-libvips@1.3.4` bajo LGPL-3.0-or-later. Son dependencias del bridge opcional, no del runtime actualmente instalado. El upstream Baileys se identifica como cliente no oficial de WhatsApp Web y no satisface el requisito de usar mecanismos oficiales; mantener el bridge desactivado y fuera de producción. Conservar sus avisos y revisar las obligaciones de redistribución antes de empaquetarlo.
- En la revisión del 8 de diciembre de 2026 se excluyeron del payload Docker de ejecución las rutas exactas `plugins/platforms/photon/` y `scripts/whatsapp-bridge/`; un smoke ARM64 y otro AMD64 emulado confirmaron que están ausentes. Sus fuentes originales, pruebas, locks y avisos permanecen en `engine/` y por tanto siguen formando parte del árbol fuente. La exclusión de la imagen reduce superficie de runtime, pero no resuelve los permisos de redistribución de un checkout público ni autoriza a borrar o activar esos componentes.
- El lock `engine/uv.lock` resuelve Daytona Analytics Client y Async `0.225.0`; sus ruedas exactas contienen LICENSE Apache-2.0. El `espeakng-loader@0.2.4` contiene wrapper MIT según su [repositorio](https://github.com/thewh1teagle/espeakng-loader), pero las ruedas fijadas también empaquetan `libespeak-ng` y datos de voz sin incluir el archivo de licencia. El [proyecto eSpeak NG](https://github.com/espeak-ng/espeak-ng) declara GPL-3.0-or-later. Esta combinación requiere revisar el alcance de las obligaciones para las ruedas que se instalen o redistribuyan; en el entorno nativo experimental observado no estaba instalado. La fuente del wheel de PyPI informa que fue publicada sin atestación de procedencia.
- Inspección read-only de la imagen `zaur-hermes:dev` reconstruida: no contiene `espeakng-loader`, ejecutables eSpeak, `node`, `npm` ni `node_modules`. El loader sigue siendo opcional en el lock Python y sus dependencias/aviso permanecen pendientes para cualquier perfil que lo instale.
- Hay logos, iconos y gráficos de Nous/Hermes en Desktop, instalador y sitio web. No se halló autorización local de marca para usarlos como identidad ZAUR. No reutilizarlos como branding.
- Las skills y los archivos descargables pueden incluir recursos con licencia o atribución que no queda cubierta por `engine/LICENSE`. El inventario de documentos legales no examina semánticamente cada imagen, fuente, dataset o archivo binario.
- Hay siete inventarios SPDX 2.3 basados en locks fijados, incluyendo los locks opcionales de Photon y node-gyp Nix; véanse los [SBOM y su alcance](docs/research/sbom/README.md). Además, el 8 de diciembre se generó un SBOM SPDX 2.3 de la imagen `zaur-hermes:dev` linux/amd64 bajo emulación (1.728 registros) y otro del `engine/website/node_modules` instalado (1.272 registros); ninguno es el SBOM de distribución ni del runtime Python nativo. Las licencias de 1.554 entradas Python/PNPM están como `NOASSERTION`; siete dependencias npm carecen de declaración en los locks. Los locks fijan versiones, no demuestran licencias compatibles.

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

Generar un SBOM del artefacto de distribución una vez que su contenido esté definido. La autenticidad de los archivos fuente de JetBrains Mono frente a una release concreta, el cumplimiento de los componentes GPL/LGPL que puedan instalarse, los dos SDK Photon, la licencia de imágenes individuales y las marcas siguen requiriendo decisión antes de redistribuir o activar esos componentes. El instalador local de Hermes utiliza el código de `engine/` y los locks upstream; puede descargar dependencias de Python y del sistema, pero no clona Hermes desde GitHub. El rescan OSV-Scanner 2.7.1 posterior al lock Nix encontró 164 ocurrencias en 6 entradas (locks/SBOM); al unificar aliases GHSA/PYSEC quedan 67 filas advisory/paquete y 60 avisos canónicos (2 críticas/33 altas/20 moderadas/5 bajas). Diez filas del CSV corresponden al placeholder local `hermes-agent==0.0.0`; quedan 57 filas atribuibles a dependencias (50 avisos: 2 críticas/32 altas/15 moderadas/1 baja). Los 60 identificadores se cotejaron con `https://api.osv.dev/v1/vulns/{id}`. El resultado no demuestra instalación o alcanzabilidad en runtime. Esto no equivale a hallazgos de runtime instalado; tampoco demuestra que esos componentes sean inocuos si se construyen o redistribuyen. Consultar `docs/research/sbom/README.md` y la auditoría de dependencias.
