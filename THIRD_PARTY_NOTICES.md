# Avisos de terceros

ZAUR conserva su licencia MIT. Esta tabla identifica software externo que los instaladores o la CI preparan; esos proyectos no están copiados en el árbol de ZAUR salvo que se indique. Mantener el aviso correspondiente si se empieza a vendorizarlos o distribuir una imagen.

| Componente | Licencia | Uso de ZAUR | Fuente / referencia |
| --- | --- | --- | --- |
| Hermes Agent `v0.23.6` (`a6d60eda2aa6d0bf59189a79647ca8e35600a141`) | MIT en `LICENSE` de la raíz; licencias anidadas pendientes de inspección local | Decisión aceptada: incorporar como archivos normales bajo `engine/`; aún no descargado ni incorporado. El prototipo actual todavía clona upstream durante la instalación/build | [Release fijada](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6), [código](https://github.com/NousResearch/hermes-agent/tree/a6d60eda2aa6d0bf59189a79647ca8e35600a141), [LICENSE](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/LICENSE) |
| `plugins/security-guidance/patterns.py` de Hermes | Apache-2.0 para el material atribuido a Anthropic; el resto del plugin declara MIT | Si se incorpora esa ruta, conservar `plugins/security-guidance/LICENSE` y `NOTICE`; documentar cambios al archivo Apache-2.0 | [NOTICE upstream](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/plugins/security-guidance/NOTICE), [licencia upstream](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/plugins/security-guidance/LICENSE) |
| Componentes MIT anidados de Hermes | MIT, titulares distintos de Nous Research | El árbol contiene licencias propias en Hermes Achievements, Hermes Bots, WhatsApp bridge, Humanizer, PDF, Microsoft Office y skills opcionales. Mantener cada archivo y su copyright si se incorpora el componente | [Árbol fijado](https://github.com/NousResearch/hermes-agent/tree/a6d60eda2aa6d0bf59189a79647ca8e35600a141) |
| WOFF2 JetBrains Mono presentes en Web/Desktop Hermes | JetBrains Mono publica SIL OFL 1.1; versión/hash y aviso de los binarios de Hermes sin confirmar | No asumir cobertura MIT. No redistribuir esos binarios hasta verificar procedencia/aviso o excluirlos del producto | [OFL oficial](https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt) |
| Logos, iconos y gráficos Hermes/Nous | Permiso de marca independiente no verificado | No reutilizar como identidad ZAUR. El inventario final debe decidir qué recursos pueden redistribuirse, sin confundir MIT de código con permiso de marca | [Árbol fijado](https://github.com/NousResearch/hermes-agent/tree/a6d60eda2aa6d0bf59189a79647ca8e35600a141) |
| Ollama `v0.40.21` | MIT | Instalador nativo Linux descarga el tarball oficial solo si el operador ejecuta la instalación; no se instala en Docker ni por el instalador macOS | [Repositorio y licencia upstream](https://github.com/ollama/ollama) |
| age `1.1.1` (Ubuntu Noble) | BSD-3-Clause | Herramienta de cifrado de backups instalada en contenedores de backup y Linux nativo | [Repositorio y licencia upstream](https://github.com/FiloSottile/age) |
| ShellCheck `0.9.0-1` (Ubuntu Noble) | GPL-3.0 | Herramienta de análisis en GitHub Actions; no dependencia de runtime ni copia de código | [Repositorio y licencia upstream](https://github.com/koalaman/shellcheck) |
| Ubuntu 24.04 base image | Licencias del proyecto Ubuntu y paquetes instalados | Base de los contenedores de desarrollo/pruebas; no es dependencia de producción | [Ubuntu](https://ubuntu.com/legal) |

No se han copiado archivos de código desde Hermes, Ollama o age al repositorio actual. Antes de publicar el árbol Hermes vendorizado, verificar localmente las rutas indicadas, conservar sus textos y copyrights y excluir recursos no redistribuibles. La fuente MIT no convierte sus dependencias en MIT ni autoriza automáticamente el uso de marcas. La imagen de desarrollo y sus avisos se revisarán por separado mediante SBOM.

## Rutas de avisos y licencias detectadas en Hermes `v0.23.6`

Este inventario procede del árbol Git oficial del commit fijado; todavía debe compararse con la importación local antes de distribuir. Se localizaron 19 rutas legales (una raíz y 18 anidadas):

- `engine/LICENSE` — MIT, Nous Research.
- `engine/plugins/security-guidance/LICENSE` y `NOTICE` — el NOTICE atribuye `patterns.py` a Anthropic bajo Apache-2.0; conservar ambos y registrar modificaciones.
- `engine/plugins/hermes-achievements/LICENSE` — MIT con atribución propia.
- `engine/apps/desktop/src/plugins/hermes-bots/LICENSE` — MIT con atribución propia.
- `engine/scripts/whatsapp-bridge/PASSKEY-LICENSE` — adaptación Baileys/WhiskeySockets bajo MIT.
- `engine/skills/creative/humanizer/LICENSE`.
- `engine/skills/productivity/pdf/LICENSE` y `microsoft-office/LICENSE`.
- `engine/optional-skills/creative/{ai-presenter-video/LICENSE,anatomy/LICENSE.txt,auteur/LICENSE,dream-loop/LICENSE.txt,ip-as-logo/LICENSE,mono-color/LICENSE.txt,system-atlas/LICENSE.txt}`.
- `engine/optional-skills/software-development/{ast-grep/LICENSE,pr-lens/LICENSE.txt}`.
- `engine/optional-skills/web-development/scrollcraft/LICENSE.txt`.

También se hallaron WOFF2 JetBrains Mono en Web/Desktop sin procedencia/versionado local verificados. La publicación upstream de JetBrains Mono usa SIL OFL 1.1; no redistribuir esos binarios dentro del producto hasta identificar su licencia exacta y añadir su aviso. Los logos y gráficos de Nous/Hermes no se deben reutilizar como branding de ZAUR; MIT de código no demuestra autorización de marca. El inventario no cubre automáticamente licencias de dependencias transitivas fijadas en manifiestos/lockfiles.

### Acciones GitHub usadas por CI

Las acciones se referencian por SHA inmutable y se ejecutan únicamente en CI con `contents: read`:

- [`actions/checkout`](https://github.com/actions/checkout) `11bd71901bbe5b1630ceea73d27597364c9af683`.
- [`docker/setup-qemu-action`](https://github.com/docker/setup-qemu-action) `29109295f81e9208d7d86ff1c6c12d2833863392`.
- [`docker/setup-buildx-action`](https://github.com/docker/setup-buildx-action) `b5ca514318bd6ebac0fb2aedd5d36ec1b5c232a2`.

No se hace push de imágenes ni se accede a secretos de CI en esta fase.
