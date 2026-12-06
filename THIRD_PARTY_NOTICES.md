# Avisos de terceros

ZAUR conserva su licencia MIT. Esta tabla identifica software externo que los instaladores o la CI preparan; esos proyectos no están copiados en el árbol de ZAUR salvo que se indique. Mantener el aviso correspondiente si se empieza a vendorizarlos o distribuir una imagen.

| Componente | Licencia | Uso de ZAUR | Fuente / referencia |
| --- | --- | --- | --- |
| Hermes Agent `v0.23.6` (`a6d60eda2aa6d0bf59189a79647ca8e35600a141`) | MIT | Clonado desde fuente durante instalación/build; todavía no está incorporado como submódulo ni modificado en el repo ZAUR | [Repositorio y licencia upstream](https://github.com/NousResearch/hermes-agent) |
| Ollama `v0.40.21` | MIT | Instalador nativo Linux descarga el tarball oficial solo si el operador ejecuta la instalación; no se instala en Docker ni por el instalador macOS | [Repositorio y licencia upstream](https://github.com/ollama/ollama) |
| age `1.1.1` (Ubuntu Noble) | BSD-3-Clause | Herramienta de cifrado de backups instalada en contenedores de backup y Linux nativo | [Repositorio y licencia upstream](https://github.com/FiloSottile/age) |
| ShellCheck `0.9.0-1` (Ubuntu Noble) | GPL-3.0 | Herramienta de análisis en GitHub Actions; no dependencia de runtime ni copia de código | [Repositorio y licencia upstream](https://github.com/koalaman/shellcheck) |
| Ubuntu 24.04 base image | Licencias del proyecto Ubuntu y paquetes instalados | Base de los contenedores de desarrollo/pruebas; no es dependencia de producción | [Ubuntu](https://ubuntu.com/legal) |

No se han copiado archivos de código desde Hermes, Ollama o age al repositorio actual. La imagen Hermes contiene el código y sus notices upstream al construirse; cualquier publicación futura debe incluir los avisos de la imagen y un SBOM.

### Acciones GitHub usadas por CI

Las acciones se referencian por SHA inmutable y se ejecutan únicamente en CI con `contents: read`:

- [`actions/checkout`](https://github.com/actions/checkout) `11bd71901bbe5b1630ceea73d27597364c9af683`.
- [`docker/setup-qemu-action`](https://github.com/docker/setup-qemu-action) `29109295f81e9208d7d86ff1c6c12d2833863392`.
- [`docker/setup-buildx-action`](https://github.com/docker/setup-buildx-action) `b5ca514318bd6ebac0fb2aedd5d36ec1b5c232a2`.

No se hace push de imágenes ni se accede a secretos de CI en esta fase.
