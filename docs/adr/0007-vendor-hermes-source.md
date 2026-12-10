# ADR 0007: Incorporar Hermes como fuente vendorizada

- **Estado:** Decisión aceptada. El 8 de diciembre se cotejó de nuevo el tag/commit/tree oficial y el árbol de archive limpio correspondiente al HEAD actual: 28.327 archivos upstream, 74 exclusiones, 71 deltas locales (9 adiciones, 62 modificaciones), 44 normalizaciones CRLF y 28.336 archivos / 277.050.746 bytes sin diferencias inesperadas de contenido/modo. No se verificó firma criptográfica. La instalación macOS desde `git archive HEAD` pasó usando `engine/` y sin clonar Hermes; no fue offline. La revisión de licencias/SBOM del motor y CI sigue abierta.
- **Fecha:** 2026-12-06.

## Contexto

ZAUR será un proyecto independiente, público y open source, con licencia MIT para el código propio. Se necesita el código fuente Hermes dentro del mismo checkout para poder modificarlo y distribuir una instalación reproducible sin submódulos, repositorios separados, acceso obligatorio al upstream ni actualizaciones automáticas.

## Fuente fijada y alcance de verificación

- Repositorio oficial: [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent).
- Release estable: [`v0.23.6`](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6), marcada por GitHub como inmutable y no prerelease.
- Objeto anotado del tag: `da946250c0b2007b2a0b04efe51815849fa63ed3`.
- El objeto Git anotado del tag es `da946250c0b2007b2a0b04efe51815849fa63ed3`; su ref peeled apunta al commit fijado `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, que a su vez apunta al tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`.
- `git verify-tag` devolvió exit 1 y `error: no signature found`; commit y tag no aportan firma verificable. La correspondencia se estableció con objetos Git oficiales, no autentica al autor.
- El cotejo final comprobó 28.401 blobs upstream: 28.327 archivos verificados y 74 exclusiones (`.coderabbit.yaml` y 73 rutas `engine/.github/**`). Cubrió 71 deltas (9 nuevas y 62 modificadas), incluido el lock Nix de `node-gyp`; las 44 normalizaciones EOL están prescritas por atributos. No hubo paths inesperados ni divergencias de contenido/modo. Evidencia y límites están en `docs/research/hermes-vendor-baseline.md` y `hermes-provenance.json`.
- La licencia raíz de ese commit es MIT, copyright © 2025 Nous Research. La revisión textual de la raíz no basta para atribuir MIT a todos los recursos, plugins, skills o componentes.
- Antes de esta fase, tras la retirada previa de `engine/.coderabbit.yaml`, el árbol local tenía 28.400 archivos físicos / 28.395 rastreados en el working tree y 277.631.913 bytes. La línea base reproducible, IDs de árbol Git y manifests SHA-256 están en [hermes-vendor-baseline.md](../research/hermes-vendor-baseline.md). No es una comprobación criptográfica contra el commit.
- La inspección local confirmó `engine/LICENSE`, licencias/atribuciones dentro de `plugins/security-guidance`, `plugins/hermes-achievements`, Desktop, el bridge WhatsApp, skills y optional-skills. `plugins/security-guidance/patterns.py` se atribuye a Anthropic bajo Apache-2.0 en su `NOTICE`; se conservan los dos avisos locales.
- El árbol incluye seis WOFF2 JetBrains Mono en Web/Desktop. Su metadata indica versión 2.305 y SIL OFL 1.1; tres hashes confirman que hay duplicados entre ambas carpetas. Se corrigió el comentario Apache-2.0 del CSS y se registró ese cambio como delta. Aún no se emparejaron los binarios por hash con un release oficial; conservar el aviso OFL y esta limitación de procedencia.
- Hay logos, iconos y gráficos Nous/Hermes sin permiso local de marca. No reutilizarlos como identidad de ZAUR.
- No se encontró `.git`, `.gitmodules`, gitlink, enlace simbólico ni puntero LFS en las extracciones verificadas. Los cinco archivos previamente ignorados están versionados y coinciden con blobs upstream. El checkout vivo conserva symlinks/cachés ignorados en `engine/.venv`, fuera de los archivos de Git; se preservaron. El [manifiesto](../research/hermes-provenance.json), el [verificador](../../scripts/verify_hermes_vendor.py) y el inventario de rutas están en la [auditoría local](../research/hermes-local-audit.md).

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
- La verificación final del 8 dic comparó objetos Git oficiales contra archive limpio de HEAD `3d724ab387a2d4b41cec21d3946ef7ce6c07b069` (tree `52857b8d2e3f6148724771aeff57b19a40f6e284`): 28.327 archivos upstream, 71 deltas declarados (9/62), 44 CRLF normalizados, 28.336 archivos y 277.050.746 bytes verificados. Las 74 exclusiones son solo las dos decisiones enumeradas; no se restauraron. El checkout vivo contiene venv/caché/symlinks ignorados que se preservaron. La comparación no verifica la firma del commit/tag.
- El delta anterior del usuario quitó `engine/.coderabbit.yaml`; el delta de esta fase retira `engine/.github/` por completo. Las pruebas upstream dedicadas a workflows/releases quedan en `engine/tests/` pero no se incluyen en la suite de regresión runtime ZAUR; no se borran pruebas útiles del motor. La suite elegida y los motivos están documentados en la auditoría de Actions.
- `scripts/install-hermes.sh` usa `engine/` y evita clone/submódulos y etapas de productos/UI. Una instalación experimental desde `git archive HEAD` pasó en macOS ARM64, verificó 11.588 archivos de payload y publicó launchers. El instalador descargó dependencias/bootstraps fijados; no es offline. Instalar desde el checkout vivo falla con exit 4 ante symlinks ignorados de `engine/.venv`, que no se borraron. Los builds/smoke ARM64 previos pasaron; la discrepancia `1e0a7fd3`/`6e73efed` se resuelve en la [línea base](../research/hermes-vendor-baseline.md): los inputs Docker relevantes del HEAD actual coinciden con `6e73efed`, pero el log original no guarda el tree hash del build. Linux Mint, AMD64 real, update/rollback nativos y launchers permanentes siguen pendientes.
- El staging conserva intacta la fuente bajo `engine/` y omite del payload instalado Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/` y `tests-js/`. Las pruebas de Hermes siguen disponibles en el árbol de fuente; estas exclusiones no borran pruebas del repositorio. El manifest inspeccionado en la imagen actual registra 11.594 archivos runtime. La medición anterior de fuente limpia y tamaño staged no representa dependencias instaladas ni tamaño de imagen.
- El smoke Compose de CI comprueba todos los volúmenes declarados en el modelo renderizado y los contenedores con la etiqueta del proyecto generado antes de ejecutar `up`; el preflight falla cerrado y no lee logs al rechazar recursos existentes.
- El delta `locked-v1` aplica allowlists slash/RPC, valida sobres JSON-RPC y bloquea discovery/registro/reconciliación MCP, scheduler y cron. El runner canónico pasó 138 regresiones seleccionadas y 116 pruebas de telemetría. En la imagen built, un `PluginManager` real aislado sin red descubrió 55 plugins con 0 imports, 0 inicializaciones y 0 activaciones; la resolución efectiva produjo cero schemas CLI. El provider `custom` se resolvió a `127.0.0.1:11434`, sin fallback y sin provider `openai`. El gateway Compose inició y el smoke comprobó la denegación del CLI clásico.
- No se extrajo ni reutilizó UI de Desktop/Webapp: los componentes dependen del workspace compartido, del estado/API del Desktop y de bridges de host. La revisión de dependencias/licencias no encontró una frontera visual estrecha aprobable para ZAUR; el runtime payload excluye interfaces Desktop/Web.
- El instalador ya no descarga Hermes upstream, pero sigue dependiendo de descargas de paquetes y bootstraps fijados. No es una instalación completamente offline.
- `THIRD_PARTY_NOTICES.md` enumera las 20 rutas locales. Se generaron inventarios SPDX desde los locks Python, PNPM y npm, pero las licencias Python/PNPM, algunos paquetes npm, recursos binarios y marcas siguen sin resolverse; el SBOM del producto distribuido queda pendiente.
- Hermes se instaló en una extracción local limpia y el gateway realizó conversaciones reales vía Ollama con `qwen3.5:4b` en loopback. `start`/`restart` permanecen cerrados hasta que haya confinement launcher macOS probado. No se conectó ninguna cuenta ni se descargó modelo. No se hicieron commits, push ni merge.
