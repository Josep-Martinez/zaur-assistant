# ADR 0007: Incorporar Hermes como fuente vendorizada

- **Estado:** Decisión aceptada. El verificador oficial pasó el 7 de diciembre en una copia limpia temporal: 28.327 archivos upstream, 57 deltas locales (9 adiciones), 44 CRLF normalizados y 28.336 archivos verificados. Los builds manuales construyeron `zaur-backup` y `zaur-llm-gateway`; la etapa Hermes falló primero por un `COPY` ausente y luego por la ruta Python predeterminada de uv no escribible. Ambos problemas se corrigieron; el build tras las correcciones y el smoke siguen pendientes. La firma del commit no está verificada; los cinco archivos previamente ignorados están rastreados.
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
- El cotejo inicial de contenido está registrado. El usuario añadió con `git add -f` los cinco archivos ignorados. El 7 dic el verificador oficial pasó en una copia limpia temporal contra GitHub: 28.327 archivos upstream, 57 deltas locales (9 adiciones), 44 CRLF normalizados, 28.336 archivos y 277.048.110 bytes verificados. El checkout vivo contiene 13.522 archivos ignorados de venv/caché que el verificador rechaza como extras; se conservaron intactos. Ninguno de estos pasos verifica criptográficamente la firma del commit.
- El delta anterior del usuario quitó `engine/.coderabbit.yaml`; el delta de esta fase retira `engine/.github/` por completo. Las pruebas upstream dedicadas a workflows/releases quedan en `engine/tests/` pero no se incluyen en la suite de regresión runtime ZAUR; no se borran pruebas útiles del motor. La suite elegida y los motivos están documentados en la auditoría de Actions.
- `scripts/install-hermes.sh` está adaptado a la fuente local y llama las etapas de dependencia y publicación de launchers. Se ejecutó durante builds ARM64 y AMD64 anteriores; una repetición en contenedor AMD64 reconoció la fuente ya instalada y terminó idempotentemente. Aún no se ha probado una instalación limpia ni que launcher y stamp funcionen en macOS/Linux nativo. El Dockerfile conserva la fuente solo en `hermes-builder` y copia runtime, launcher, `tools/` e `installs/` a la etapa final. El build manual inicial creó backup y relay, pero Hermes falló por `COPY` ausente; tras corregirlo, el siguiente build falló porque uv no podía escribir el Python bootstrap en `/home/zaur/.local/share/uv/python`. El Dockerfile ahora fija la ruta temporal bajo `/tmp` solo en el builder, y el wrapper limpia el contenido parcial sin intentar borrar `/opt/hermes-agent`. Pasaron 10 pruebas estructurales/preflight y 1 de cleanup; falta validar el build y smoke tras ambos fixes.
- El staging conserva intacta la fuente bajo `engine/` y omite del payload instalado Desktop/Electron, `apps/shared`, TUI, Web, Website, `tests/` y `tests-js/`. Las pruebas de Hermes siguen disponibles en el árbol de fuente; estas exclusiones no borran pruebas del repositorio. La medición actual, reproducida desde una fuente limpia, es 11.588 archivos runtime / 97.874.220 bytes de fuente; el árbol staged ocupa 99.557.527 bytes al incluir el manifiesto y el marcador de vendor. No representa dependencias instaladas ni tamaño de imagen.
- El smoke Compose de CI comprueba todos los volúmenes declarados en el modelo renderizado y los contenedores con la etiqueta del proyecto generado antes de ejecutar `up`; el preflight falla cerrado y no lee logs al rechazar recursos existentes.
- El delta de seguridad `locked-v1` aplica allowlists de slash/RPC, valida los sobres JSON-RPC y bloquea discovery/registro/reconciliación MCP, scheduler y rutas de ejecución cron. Los plugins requieren identidad exacta en `plugins.enabled`; existe un diagnóstico de activación basado en registros efectivos y dependencias. Las regresiones seleccionadas de MCP/cron/RPC/sesiones/WebSocket y política de plugins pasaron (133 tests); las cinco pruebas de `cron_fire_control` pasaron en una ejecución manual del host. El CLI Hermes aislado listó los 56 plugins como `not enabled`; el gateway no pudo arrancar en el sandbox por su socket de control, así que sigue pendiente observar imports/handlers efectivos.
- No se extrajo ni reutilizó UI de Desktop/Webapp: sus componentes dependen del workspace compartido, del estado/API del Desktop y de bridges de host, por lo que todavía no existe una selección con una frontera ZAUR revisada.
- El instalador ya no descarga Hermes upstream, pero sigue dependiendo de descargas de paquetes fijados y del bootstrap uv/Python. No es una instalación completamente offline.
- `THIRD_PARTY_NOTICES.md` enumera las 20 rutas locales. Se generaron inventarios SPDX desde los locks Python, PNPM y npm, pero las licencias Python/PNPM, algunos paquetes npm, recursos binarios y marcas siguen sin resolverse; el SBOM del producto distribuido queda pendiente.
- Hermes se instaló y ejecutó dentro de imágenes/contenedores Docker en pruebas previas; el modelo Ollama local existente se probó directamente, sin descargar modelos. No se conectó ninguna cuenta. No se hicieron commits, push ni merge.
