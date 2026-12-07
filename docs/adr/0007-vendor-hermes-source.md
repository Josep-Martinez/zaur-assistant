# ADR 0007: Incorporar Hermes como fuente vendorizada

- **Estado:** Decisión aceptada. El cotejo por API, la normalización CRLF y la ejecución del instalador en Docker son evidencia histórica del 6 de diciembre; no se repitieron sobre los cambios de esta revisión. El intento del 7 de diciembre de consultar GitHub falló por DNS/red. La firma del commit no está verificada; los cinco archivos previamente ignorados ya están rastreados.
- **Fecha:** 2026-12-06.

## Contexto

ZAUR será un proyecto independiente, público y open source, con licencia MIT para el código propio. Se necesita el código fuente Hermes dentro del mismo checkout para poder modificarlo y distribuir una instalación reproducible sin submódulos, repositorios separados, acceso obligatorio al upstream ni actualizaciones automáticas.

## Fuente fijada y alcance de verificación

- Repositorio oficial: [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent).
- Release estable: [`v0.23.6`](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6), marcada por GitHub como inmutable y no prerelease.
- Objeto anotado del tag: `da946250c0b2007b2a0b04efe51815849fa63ed3`.
- El objeto del tag apunta al commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, que coincide con el pin previamente seleccionado.
- La API de GitHub informa que el tag no está firmado (`verified: false`, motivo `unsigned`); por tanto, el pin se verificó contra metadatos de GitHub, no mediante firma criptográfica del mantenedor.
- El commit apunta al árbol Git `2ff79868c0292a25e97655bb836fc5d36c1839a8`. La comparación recursiva de rutas y blob SHA-1 del árbol local confirma coincidencia para el contenido conservado, con las eliminaciones deliberadas de `.github/**` y `.coderabbit.yaml`.
- La licencia raíz de ese commit es MIT, copyright © 2025 Nous Research. La revisión textual de la raíz no basta para atribuir MIT a todos los recursos, plugins, skills o componentes.
- Antes de esta fase, tras la retirada previa de `engine/.coderabbit.yaml`, el árbol local tenía 28.400 archivos físicos / 28.395 rastreados en el working tree y 277.631.913 bytes. La línea base reproducible, IDs de árbol Git y manifests SHA-256 están en [hermes-vendor-baseline.md](../research/hermes-vendor-baseline.md). No es una comprobación criptográfica contra el commit.
- La inspección local confirmó `engine/LICENSE`, licencias/atribuciones dentro de `plugins/security-guidance`, `plugins/hermes-achievements`, Desktop, el bridge WhatsApp, skills y optional-skills. `plugins/security-guidance/patterns.py` se atribuye a Anthropic bajo Apache-2.0 en su `NOTICE`; se conservan los dos avisos locales.
- El árbol incluye seis WOFF2 JetBrains Mono en Web/Desktop. El CSS los etiqueta Apache-2.0, mientras que la familia JetBrains Mono se publica bajo OFL 1.1; no se identificaron hash/versión ni aviso OFL del binario importado. Resolver antes de redistribuirlos como parte del producto.
- Hay logos, iconos y gráficos Nous/Hermes sin permiso local de marca. No reutilizarlos como identidad de ZAUR.
- No se encontró `.git`, `.gitmodules`, gitlink, enlace simbólico ni puntero LFS en `engine/`. Cinco archivos presentes están ignorados por el `.gitignore` upstream; se añadieron con `git add -f` y ahora están en el índice y en `HEAD`. El [manifiesto](../research/hermes-provenance.json), el [verificador](../../scripts/verify_hermes_vendor.py) y el inventario de rutas están en la [auditoría local](../research/hermes-local-audit.md).

## Decisión

El usuario incorporó manualmente el árbol como archivos normales bajo `engine/`. No conservar `.git`, `.gitmodules`, subtree, otro remoto ni un repositorio Hermes independiente. La comparación contra la API oficial de GitHub demuestra correspondencia de contenido con el árbol del SHA fijado, pero no verifica la autoría del commit sin firma. Conservar licencias, notices y copyrights de todo lo que se redistribuya; resolver recursos o componentes cuya licencia no se haya verificado antes de empaquetarlos. No reutilizar marcas ni gráficos Nous/Hermes como identidad ZAUR sin permiso documentado.

ZAUR conserva su licencia MIT para el código propio, mantiene atribución visible y declara que es un proyecto independiente, no oficial ni respaldado por Nous Research. La licencia MIT de Hermes se conserva junto al código y no sustituye los avisos de terceros que pueda contener el árbol.

El instalador final consume el árbol `engine/` del checkout. No clona Hermes ni exige contacto con GitHub durante instalación/actualización ordinaria. Hermes no se actualiza automáticamente. Un cambio de pin requiere revisar el nuevo tag y SHA, release, seguridad, dependencias, licencias, diferencias y pruebas; aplicar los cambios manualmente, actualizar los avisos y documentar rollback al árbol anterior.

## Alternativas consideradas

| Alternativa | Decisión |
| --- | --- |
| Submódulo | Rechazado: añade otro repositorio y requiere resolución/autenticación del submódulo al clonar e instalar. |
| Git subtree | Rechazado: cumple el repositorio único, pero conserva operaciones de importación/exportación de historial que ZAUR no necesita. |
| Fork/repositorio Hermes separado | Rechazado: no se necesita un segundo repositorio; el fork público añade gestión de cambios upstream sin aportar ventaja necesaria. |
| Clone de upstream durante instalación | Rechazado: impone red y disponibilidad del upstream y no entrega las modificaciones vendorizadas en el checkout. |

## Consecuencias y límites

- `engine/.github/` se elimina como delta deliberado de ZAUR tras capturar sus 73 archivos y su manifest previo. Incluía 48 workflows, 11 acciones compuestas y configuración CI/release/servicios Nous; no contenía código runtime ni avisos de licencia propios. Ninguna acción o helper upstream se copia. El detalle y disposición están en [github-actions-audit.md](../research/github-actions-audit.md).
- El historial Git de Hermes no se incorpora al historial de ZAUR. La procedencia se registra con repo, tag, SHA, fecha de importación y avisos; las actualizaciones se revisan como diffs entre árboles.
- El cotejo inicial de contenido está registrado. El usuario añadió con `git add -f` los cinco archivos ignorados. En la ejecución del 6 dic, `python3 scripts/verify_hermes_vendor.py` comparó 28.327 archivos con la línea base local: las 44 diferencias observadas correspondían a finales CRLF normalizados según los atributos Git, sin diferencias restantes de contenido ni modo. En la revisión del 7 dic el verificador no pudo llegar a GitHub por DNS/red, así que los cambios locales actuales no se han vuelto a cotejar. Ninguno de estos pasos verifica criptográficamente la firma del commit.
- El delta anterior del usuario quitó `engine/.coderabbit.yaml`; el delta de esta fase retira `engine/.github/` por completo. Las pruebas upstream dedicadas a workflows/releases quedan en `engine/tests/` pero no se incluyen en la suite de regresión runtime ZAUR; no se borran pruebas útiles del motor. La suite elegida y los motivos están documentados en la auditoría de Actions.
- `scripts/install-hermes.sh` está adaptado a la fuente local y llama las etapas de dependencia y publicación de launchers. Se ejecutó durante builds ARM64 y AMD64 anteriores; una repetición en contenedor AMD64 reconoció la fuente ya instalada y terminó idempotentemente. Aún no se ha probado una instalación limpia ni que launcher y stamp funcionen en macOS/Linux nativo. El Dockerfile de esta revisión conserva la fuente solo en la etapa `hermes-builder` y copia el runtime instalado/launcher a la etapa final; 2 pruebas estructurales pasaron el 7 dic, pero el daemon Docker no estuvo accesible y la imagen actual no se construyó.
- El instalador ya no descarga Hermes upstream, pero sigue dependiendo de descargas de paquetes fijados y del bootstrap uv/Python. No es una instalación completamente offline.
- `THIRD_PARTY_NOTICES.md` enumera las 20 rutas locales. Se generaron inventarios SPDX desde los locks Python, PNPM y npm, pero las licencias Python/PNPM, algunos paquetes npm, recursos binarios y marcas siguen sin resolverse; el SBOM del producto distribuido queda pendiente.
- Hermes se instaló y ejecutó dentro de imágenes/contenedores Docker en pruebas previas; el modelo Ollama local existente se probó directamente, sin descargar modelos. No se conectó ninguna cuenta. No se hicieron commits, push ni merge.
