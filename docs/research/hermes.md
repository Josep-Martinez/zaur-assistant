# Evaluación de Hermes Agent para ZAUR

**Revisión:** 6 de diciembre de 2026. **Resultado:** runtime seleccionado provisionalmente; Hermes v0.23.6 arrancó en Docker y pasó una conversación mock y persistencia de sesión. El relay a Ollama local no pasó por la restricción loopback del host; faltan auditoría de interfaces efectivas e instalación nativa.

## Release y revisión fijadas

La release estable más reciente publicada en la revisión fue `v0.23.6`, publicada el 1 de diciembre de 2026. El tag apunta al commit completo `a6d60eda2aa6d0bf59189a79647ca8e35600a141`. La release declara la etiqueta de código inmutable. El commit queda en [versions.env](../../versions.env); no se usa `stable`, `latest` ni una rama mutable.

Ollama se fija en `v0.40.21`, release estable más reciente observada en esta revisión; sus SHA256 de Linux AMD64/ARM64/ROCm concuerdan con los assets publicados por upstream. No se descargó ni instaló en esta sesión.

La release API de GitHub confirma que `v0.23.6` apunta al commit fijado; el objeto anotado del tag es `da946250c0b2007b2a0b04efe51815849fa63ed3`. GitHub marca el tag sin firma (`verified: false`, `unsigned`), así que la correspondencia se verificó contra metadatos oficiales, no mediante firma del mantenedor.

El usuario incorporó manualmente el código fuente local bajo `engine/`; esta página conserva la investigación previa, no sustituye la auditoría de ese árbol. El verificador local pasa contra la línea base con 44 finales CRLF normalizados; la copia no conserva el repositorio `.git` original ni verifica la firma del commit. El instalador se ejecutó en build Docker y pasó repetición idempotente; Hermes arrancó y completó una conversación mock en Compose. El Mac ya disponía de Ollama v0.40.21 y un modelo local; la inferencia directa pasó, pero el relay Docker al bind loopback no. La auditoría detallada está en [Auditoría del código local](hermes-local-audit.md).

El inventario remoto previo registró **28.401 blobs y 277.621.099 bytes** según metadatos de GitHub. Antes de consolidar CI, el árbol local tenía **28.400 archivos físicos / 28.395 rastreados** y **277.631.913 bytes**. Tras eliminar `engine/.github/` como delta deliberado de ZAUR, tenía **28.327 archivos físicos / 28.322 rastreados** y **276.904.974 bytes**; después se añadieron los cinco archivos ignorados y actualmente los 28.327 están rastreados. Los inventarios no demuestran coincidencia con el SHA. La línea base local está en [hermes-vendor-baseline.md](hermes-vendor-baseline.md). El inventario local identificó 20 documentos de licencia/atribución.

## Reutilizar, configurar y crear

| Área | Reutilizar de Hermes | Configuración/política ZAUR | Desarrollo futuro de ZAUR |
| --- | --- | --- | --- |
| Motor | Loop del agente, registro de herramientas, CLI y clientes de gateway | Fijar release; ocultar toolsets no admitidos | Adaptador de autorización solo si una brecha probada no se resuelve en config/plugins |
| Sesiones y memoria | Sesiones persistentes y memoria incorporada | Backups cifrados, retención y datos fuera del repositorio | Preferencias/estado estructurado solo donde archivos de memoria no basten |
| Cron | Scheduler y almacenamiento del gateway | Herramientas de creación por el agente desactivadas inicialmente | UI para resúmenes operador-configurados; acciones aprobadas y no scripts arbitrarios |
| Plugins, skills y MCP | Mecanismos de extensión existentes | Plugins no habilitados; catálogo y conexiones fuera del conjunto del agente; los writes a skills/memoria requieren aprobación | Extensiones ZAUR estrechas si no existe alternativa compatible |
| Ollama | Proveedor OpenAI-compatible/custom disponible en el runtime | Único endpoint local, sin cadena de fallback | Estado local y selección de modelo mediante UI futura |
| Canales | Adaptadores Hermes existentes cuando cumplan condiciones | Mantener todos los no configurados apagados y aplicar allowlists | Ningún canal personal en esta fase |
| UI | Gateway, APIs y componentes presentacionales solo tras revisión | No habilitar Webapp de administración del host | Web ZAUR propia, backend fino solo para acciones que Hermes no autorice con granularidad |
| Instalación | Etapa upstream `python-deps` y publicación de launchers sobre `engine/` local | Evitar `repository` (clone) y `products` (UI); pin declarado; update externo | Servicios/config del host de ZAUR; instalación aún no ejecutada |

Hermes no equivale a conectores de correo personales: un adaptador de correo de mensajería no implica poder listar un buzón Gmail/Outlook. Calendario, documentos y conectores personales deben verificarse uno a uno por operación, scopes y licencia.

El inventario por requisito, con las brechas que ZAUR tendría que cubrir, está en [Mapa funcional](feature-map.md). Es una clasificación de diseño: no declara implementada ninguna integración personal.

## Toolsets y configuración

La configuración común está en [config/hermes.yaml](../../config/hermes.yaml). Usa `agent.disabled_toolsets` para suprimir toolsets, mantiene memoria y skills, deja vacíos los allowlists de plugins y servidores MCP, bloquea catálogo/conexiones, desactiva instalación lazy y mantiene Webapp apagada. Los cambios de memoria/skills pasan por aprobación nativa. El proveedor principal es `custom` y `fallback_providers` está vacío. El código de `agent/auxiliary_client.py` permite una cadena comercial built-in para auxiliares solo cuando el proveedor principal es vacío o `auto`; por tanto, el `custom` explícito más fallback vacío del perfil bloquea esa ruta en este SHA. Aun falta verificar que `ZAUR_LLM_BASE_URL` sea exclusivamente local en cada host y comprobar egress con runtime real. En Hermes v0.23.6 no existe el toolset `messaging` ni una herramienta agent-callable `send_message`; deshabilitar toolsets no apaga adaptadores del gateway ni slash commands como `/goal` y `/loop`, que deben mantenerse sin canales ni credenciales y auditarse antes de habilitar. `plugins.enabled: []` no bloquea la carga de todo código bundled. `security.allow_lazy_installs: false` evita la descarga/instalación de defaults del catálogo según el código fijado. La auditoría estática rechaza toolsets añadidos fuera de la lista atómica revisada.

La referencia y el código exactos de `v0.23.6` discrepan sobre `coding`: la tabla de docs lo describe como composite, pero `tools/toolsets.py` lo resuelve como postura y desactivarlo no retira herramientas core en este pin. `debugging` y `safe` sí son composites normales; aquí son redundantes con los bloqueos atómicos y se excluyen para no depender de composites. La auditoría local comprueba los nombres exactos en YAML, pero `./zaur dev audit-tools` aún debe pedir a Hermes la selección runtime. **La lista efectiva no se ha contrastado ejecutando Hermes**, por lo que la configuración todavía no está aprobada para tratar datos personales. Un toolset desactivado solo se retira de la superficie del modelo; el proceso y los plugins cargados siguen teniendo los permisos del sistema operativo. Las herramientas `skills_list`, `skill_view` y `skill_manage` siguen disponibles: `skills.write_approval` prepara los cambios para aprobación, no oculta `skill_manage`; no es un sistema de aislamiento.

La web oficial de documentación es una referencia viva y no está fijada a esta revisión. Cuando una página viva difiere del comportamiento de ZAUR, comprueba el código local y pruebas de la revisión declarada; como el árbol local no conserva Git metadata, verifica primero su correspondencia con el SHA. La auditoría actual se basa en código local, pero no sustituye pruebas de runtime.

### Componentes que no deben eliminarse sin un análisis adicional

- Gateway/sesiones y su estado local, incluso si no hay canales personales configurados.
- Persistencia, memoria, cron, skill loader, APIs y las interfaces MCP upstream que implementen capacidades futuras requeridas; no se configura ningún servidor MCP en esta fase.
- Dependencias instaladas por el runtime para su propio CLI/gateway, aunque el toolset no se exponga al modelo.
- Componentes opcionales cuya importación sea perezosa o dependiente de configuración: medir primero proceso, memoria, CPU, tiempos y superficie activa.

El ahorro de tamaño no es objetivo suficiente para borrar código. Desactivar un toolset o evitar descargar Chromium suele ser reversible y menos costoso que mantener un fork divergente.

## Instalador y dependencias

El instalador POSIX del SHA exacto permite fijar commit, directorio de checkout y `HERMES_HOME`, y ejecutarse en modo no interactivo. `scripts/install.sh` construye `pm_args=(install)` y agrega `--without agent-browser` / `--without cua-driver` con los flags `--skip-browser` y `--skip-computer-use`. `pm/cli.py` confirma que una instalación completa sincroniza el extra Python `all` por defecto; en ese pin el extra agrupa `cron`, `pty`, `mcp`, `uvloop`, `sms`, `acp`, `google`, `web` y `youtube`. Los skips omiten Chromium y CUA, pero no reducen el conjunto Python. El CLI de PM sí expone `--extra NAME`, pero el instalador fuente no permite seleccionar esos extras y sustituir su etapa Python por una selección explícita requiere verificar el orden de etapas y el cierre de importaciones del CLI/gateway. El instalador corrió durante builds Docker y su ruta idempotente pasó en repetición; no se midió el footprint ni la instalación limpia nativa.

El wrapper ZAUR ejecuta el instalador del checkout verificado; no usa `curl | bash`. La inspección del script y manifiesto de dependencias del commit se hizo de forma remota, no ejecutando ese árbol. Una ruta alternativa basada en `--extra` solo se considerará tras pruebas de regresión que cubran CLI, gateway, cron, memoria, skills, providers y ambas arquitecturas.

El launcher normal de una instalación fuente POSIX es `~/.local/bin/hermes`. La ruta `hermes-<short-sha>` está documentada para otro tipo de builds; no se usa para la instalación fuente.

El proyecto no reemplaza el gestor de dependencias de Hermes ni mantiene una segunda lista Python. El checkout fijado incluye las dependencias/lock upstream correspondientes a esa revisión. Ubuntu base, versión de `age`, versión de Ollama y SHA256 de los tarballs Ollama también se fijan en el proyecto. El instalador APT de paquetes base todavía depende del índice oficial vivo; no es una imagen de repositorio congelado y la reproducibilidad bit a bit queda pendiente.

Ollama Linux se instala en primer plano solo en el instalador Linux. Versión existente distinta de la fijada o servicio con `EnvironmentFile` / bind no verificable produce un fallo cerrado; no reemplaza una instalación ajena. La validación no se ejecutó por no estar en Linux.

## Interfaz: Desktop, Webapp, Dashboard y APIs

| Interfaz | Evaluación para ZAUR |
| --- | --- |
| Hermes Desktop | Cliente Electron de escritorio; hereda las capacidades del gateway y agrega acciones nativas. No es el panel mínimo multiplataforma solicitado. |
| Hermes Webapp / Desktop workspace | El gateway sirve chat/sesiones, perfiles, capacidades, canales, tareas programadas y herramientas de escritorio. Incluye árbol de archivos del host, Git y terminal. Hermes advierte que un usuario autenticado puede ejecutar comandos del usuario OS y alcanzar sus archivos, Git, entorno y credenciales. Se deja apagado. |
| Dashboard legado | Comando/API legado de administración; la documentación actual lo marca deprecado en favor de Webapp/Desktop. No debe ser base nueva. |
| Gateway | Mantener como runtime central. Los adaptadores de chat usan su protocolo en el mismo proceso. La red local de Compose solo contiene Hermes y el relay de inferencia. |
| APIs | La documentación distingue HTTP + SSE, API compatible con OpenAI y WebSocket JSON-RPC `hermes-gateway-v1` en `/api/ws`, con ticket de uso limitado para conexión. No exponer esas APIs completas a una LAN sin autenticación y autorización ZAUR. |
| Componentes frontend | Posible reutilización de componentes visuales/presentacionales si la ruta exacta de código, MIT, dependencias y acceso a Node/browser se revisan. No reutilizar páginas/controles de terminal, filesystem, perfiles o administración como UI de ZAUR. |

### Decisión recomendada para ZAUR Web

ZAUR debe tener una aplicación web propia para identidad, preferencias, integraciones, permisos, automatizaciones y diagnóstico. Para el chat, usar el gateway Hermes en lugar de implementar otro agente. La UI se conectará a un conjunto estrecho de operaciones; nunca debe pasar secretos al navegador ni ser un proxy sin filtro al Webapp/API completa.

React + TypeScript + Vite son una opción práctica para una UI independiente; Tailwind/shadcn son detalles visuales opcionales. Un backend complementario se justificará solo si se necesita guardar configuración ZAUR, aplicar autorización de servidor o traducir operaciones que el gateway no expone con granularidad segura. No se elige ni se implementa todavía un framework de backend, DB ni microservicio.

## Seguridad y amenazas

- La configuración declarativa de tools no impide que un plugin, skill, hook o MCP in-process lea cualquier archivo accesible a la cuenta.
- Hermes se presenta como single-user/single-tenant para varias herramientas; su Webapp es una interfaz de control del proceso, no un panel aislado.
- El contenedor corre con UID/GID `10001`, rootfs de solo lectura, `cap_drop: ALL`, volúmenes separados de estado/config y sin montar credenciales en el runtime del agente. Las opciones Compose aún no se han probado contra un daemon.
- El relay limita las rutas/proveedor a una raíz fija (`host.docker.internal:11434`) y no registra cuerpos de solicitud. Esto limita el destino por código, pero no equivale a firewall probado ni a control de egress OS.
- Linux nativo propone usuario `zaur`, systemd y red local. Falta validar que todas las APIs de Hermes funcionan bajo `ProtectSystem`, `IPAddressDeny` y rutas escritas permitidas.
- macOS LaunchAgent se ejecutaría como el usuario interactivo; no es apto para correo o páginas hostiles sin otra frontera.
- No uses correo, navegador ni contenido externo con ese runtime hasta completar el confinamiento.

## Licencias y procedencia

La licencia raíz de la revisión fijada es MIT, copyright © 2025 Nous Research; no hay `NOTICE` en la raíz. El barrido del árbol oficial encontró avisos adicionales, por lo que la licencia raíz no debe presentarse como la licencia única de todos los archivos:

- `plugins/security-guidance/{LICENSE,NOTICE}`. El `NOTICE` atribuye `plugins/security-guidance/patterns.py` a `anthropics/claude-plugins-official`, revisión `0bde168`, bajo Apache-2.0. Conservar ambos avisos y registrar cualquier modificación de ese archivo.
- Licencias MIT adicionales: `plugins/hermes-achievements/LICENSE`, `apps/desktop/src/plugins/hermes-bots/LICENSE`, `scripts/whatsapp-bridge/PASSKEY-LICENSE`, `skills/creative/humanizer/LICENSE`, `skills/productivity/pdf/LICENSE`, `skills/productivity/microsoft-office/LICENSE`, `optional-skills/creative/{ai-presenter-video/LICENSE,anatomy/LICENSE.txt,auteur/LICENSE,dream-loop/LICENSE.txt,ip-as-logo/LICENSE,mono-color/LICENSE.txt,system-atlas/LICENSE.txt}`, `optional-skills/software-development/{ast-grep/LICENSE,pr-lens/LICENSE.txt}` y `optional-skills/web-development/scrollcraft/LICENSE.txt`. Conservar cada copyright y texto de licencia junto a su componente.
- Seis WOFF2 JetBrains Mono en Web/Desktop son tres archivos duplicados. No son necesarios para ZAUR mientras no se reutilicen esas interfaces. El CSS los llama Apache-2.0, pero no se verificaron versión/hash ni el aviso aplicable a esos binarios; mantenerlos fuera del runtime y del paquete ZAUR y resolver su redistribución en el repositorio antes de publicarlo.
- El árbol contiene logos, iconos y gráficos de Hermes/Nous sin un permiso de marca independiente localizado. No usarlos como identidad visual ZAUR; confirmar el alcance de redistribución antes de empaquetarlos.

No se descargó ni incorporó el árbol. Antes de publicar el código vendorizado se deben preservar los archivos de licencia/NOTICE, comprobar los binarios y realizar inventario de licencias de dependencias externas referenciadas por locks y manifiestos. El inventario remoto no basta como SBOM.

## Fuentes primarias

- [Release estable Hermes v0.23.6](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6)
- [Código Hermes en el commit fijado](https://github.com/NousResearch/hermes-agent/tree/a6d60eda2aa6d0bf59189a79647ca8e35600a141)
- [Instalador fuente de Hermes en el commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/scripts/install.sh)
- [Gestor y cierre de dependencias del commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/pm/cli.py)
- [Registro y resolución de toolsets del commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/tools/toolsets.py)
- [Descubrimiento y allowlist de plugins del commit fijado](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/hermes_cli/plugins_discovery.py)
- [Distribuciones e instalación](https://hermes-agent.nousresearch.com/docs/getting-started/installation)
- [Hermes Desktop y Webapp](https://hermes-agent.nousresearch.com/docs/user-guide/desktop)
- [CLI y herramientas](https://hermes-agent.nousresearch.com/docs/reference/cli-commands)
- [Configuración](https://hermes-agent.nousresearch.com/docs/user-guide/configuration)
- [Referencia de toolsets](https://hermes-agent.nousresearch.com/docs/reference/toolsets-reference)
- [Arquitectura de Hermes](https://hermes-agent.nousresearch.com/docs/developer-guide/architecture)
- [Política de seguridad](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/SECURITY.md)
- [Release Ollama v0.40.21 y hashes](https://github.com/ollama/ollama/releases/tag/v0.40.21)
