# ADR 0007: Incorporar Hermes como fuente vendorizada

- **Estado:** Decisión aceptada; importación pendiente por bloqueo de descarga en el entorno.
- **Fecha:** 2026-12-06.

## Contexto

ZAUR será un proyecto independiente, público y open source, con licencia MIT para el código propio. Se necesita el código fuente Hermes dentro del mismo checkout para poder modificarlo y distribuir una instalación reproducible sin submódulos, repositorios separados, acceso obligatorio al upstream ni actualizaciones automáticas.

## Fuente fijada y verificación

- Repositorio oficial: [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent).
- Release estable: [`v0.23.6`](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6), marcada por GitHub como inmutable y no prerelease.
- Objeto anotado del tag: `da946250c0b2007b2a0b04efe51815849fa63ed3`.
- El objeto del tag apunta al commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, que coincide con el pin previamente seleccionado.
- La API de GitHub informa que el tag no está firmado (`verified: false`, motivo `unsigned`); por tanto, el pin se verificó contra metadatos de GitHub, no mediante firma criptográfica del mantenedor.
- La licencia raíz de ese commit es MIT, copyright © 2025 Nous Research. La revisión textual de la raíz no basta para atribuir MIT a todos los recursos, plugins, skills o componentes.
- El recorrido completo de metadatos GitHub cubrió los 38 subárboles (sin truncar) y encontró 28.401 blobs, 277.621.099 bytes según `size` de GitHub (264,76 MiB). La suma incluye código, binarios, assets, PDFs y vídeos; no es tamaño comprimido ni conteo de código fuente exclusivo. Se identificaron 19 rutas de documentos legales: `LICENSE` raíz y 18 anidadas.
- El recorrido del árbol Git oficial encontró avisos/licencias anidados: `plugins/security-guidance/{LICENSE,NOTICE}`, `plugins/hermes-achievements/LICENSE`, `apps/desktop/src/plugins/hermes-bots/LICENSE`, `scripts/whatsapp-bridge/PASSKEY-LICENSE`, `skills/creative/humanizer/LICENSE`, `skills/productivity/{pdf,microsoft-office}/LICENSE` y licencias dentro de `optional-skills/`. `plugins/security-guidance/patterns.py` incorpora material de Anthropic bajo Apache-2.0, atribuido por su `NOTICE`; ese archivo requiere mantener los avisos y registrar modificaciones.
- El árbol incluye fuentes WOFF2 de JetBrains Mono en Web/Desktop; la licencia oficial de JetBrains Mono es OFL 1.1, pero no se verificó la versión/hash ni el aviso asociado a los binarios de Hermes. Si se conservan, hay que resolver esa procedencia y distribuir bajo OFL por separado; no asumir MIT.
- También hay numerosos logos, iconos y gráficos de Nous/Hermes sin permiso de marca independiente localizado. No reutilizarlos como identidad de ZAUR; verificar antes de redistribuirlos como recursos propios.

## Decisión

Una vez accesible el archivo fuente exacto, incorporarlo como archivos normales bajo `engine/` en el repositorio ZAUR. No conservar `.git`, `.gitmodules`, subtree, otro remoto ni un repositorio Hermes independiente. Conservar licencias, notices y copyrights de todo lo que se redistribuya; resolver cualquier recurso o componente cuya licencia no se haya verificado antes de empaquetarlo. No reutilizar marcas ni recursos gráficos de Nous/Hermes como identidad de ZAUR sin permiso documentado.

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

- Se conserva la revisión completa, no una selección parcial. La reducción del motor se hará después, con mapa de dependencias, licencias, pruebas de regresión y justificación de seguridad/rendimiento.
- El historial Git de Hermes no se incorpora al historial de ZAUR. La procedencia se registra con repo, tag, SHA, fecha de importación y avisos; las actualizaciones se revisan como diffs entre árboles.
- El árbol de la revisión no está presente todavía: el shell de esta sesión no puede resolver `github.com`, incluso después de que el usuario autorizara el acceso. La conexión de GitHub disponible permite leer respuestas de texto, pero no descargar el archivo binario al workspace. Hay un barrido de nombres de licencia/notice en los árboles Git remotos, pero no conteo local de archivos/tamaño, ni verificación de todos los archivos de aviso, assets binarios y dependencias externas.
- El instalador existente aún descarga upstream y no cumple la decisión. No se debe anunciar la instalación como autocontenida hasta adaptar y verificar ese flujo.
- No se ha instalado ni ejecutado Hermes, ni se ha conectado una cuenta o descargado un modelo.
