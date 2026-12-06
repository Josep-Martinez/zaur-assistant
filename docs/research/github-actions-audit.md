# Auditoría de GitHub Actions de Hermes para ZAUR

**Revisión e implementación:** 6 de diciembre de 2026. **Motor declarado:** Hermes `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`.

El inventario de los 48 workflows se hizo sobre el código local real de Hermes. Esta fase ya consolidó la CI de ZAUR en `.github/`, eliminó `engine/.github/`, preservó las pruebas runtime relevantes y registró el delta previo en [hermes-vendor-baseline.md](hermes-vendor-baseline.md). La validación local y los límites se registran en [testing-and-ci.md](../testing-and-ci.md). No se modificó configuración remota de GitHub ni se ejecutaron workflows alojados.

## Resultado

ZAUR tiene una única carpeta de configuración GitHub en la raíz: `.github/`. El inventario previo encontró `engine/.github/` con 48 workflows, 11 acciones compuestas y 14 archivos de configuración/plantillas auxiliares. La copia anidada ya se eliminó; el único workflow de ZAUR está en `.github/workflows/quality.yml`.

GitHub descubre workflows en `.github/workflows/` de la raíz del repositorio. La configuración upstream anidada no se ejecutaba desde ZAUR y no se copió; sus lanes de publicación, credenciales, servicios y permisos de Nous Research se descartaron. [Documentación de GitHub sobre la ubicación y descubrimiento de workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows).

La implementación actual conserva un solo workflow `quality.yml`, con jobs de policy/scripts, matrix nativa, auditoría de dependencias/licencias y matrix de containers. Incluye Dependabot semanal para Actions y una plantilla de PR propia. No hay publicación automática, secretos en PR, servicios externos, runners propios ni acciones de escritura.

## Inventario y disposición de los 48 workflows upstream

El README upstream declara 47 workflows, pero el directorio contiene 48 archivos YAML. El índice de abajo se basa en los nombres y contenido local y en el mapa incluido en `engine/.github/workflows/README.md`.

| Workflow | Función upstream | Disposición para ZAUR |
| --- | --- | --- |
| `archive-inputs.yml` | Archiva artefactos fijados en Cloudflare R2. | Excluir: almacén externo y credenciales de release. |
| `bootstrap-installer-build.yml` | Construye y firma instaladores Hermes para macOS y Windows. | Excluir: Azure, Apple y certificados de firma/notarización. |
| `bootstrap-installer.yml` | Comprueba el bootstrap/instalador Hermes. | No copiar: el instalador de ZAUR tiene otro flujo y debe probarse con código local. |
| `canary-e2e.yml` | Orquesta pruebas E2E sobre releases canary. | Excluir: depende del ciclo de releases y permisos adicionales. |
| `canary-release.yml` | Publica tags canary y lanza releases. | Excluir: modifica releases y usa R2. |
| `catalog-core-imports.yml` | Actualiza datos del catálogo con un GitHub App y crea PR. | Excluir: catálogo y escritura automática de GitHub. |
| `catalog-dead-repos.yml` | Detecta entradas de catálogo inactivas y abre PR. | Excluir: catálogo, GitHub App y escritura en repositorio. |
| `catalog-tests.yml` | Valida catálogo de plugins. | Excluir: ZAUR no adopta el catálogo upstream. |
| `ci-review-comment.yml` | Comenta y actualiza el estado de un PR tras `workflow_run`. | Excluir: comentario automático, permiso `pull-requests: write` y entrada de artefactos de otro workflow. |
| `ci.yaml` | Orquesta pruebas y genera `All required checks pass (v2)`, el check requerido que documenta Hermes. | Se reutiliza solo la idea de checks con nombre estable; ZAUR usa jobs de lectura sin agregador GitHub remoto. |
| `deploy-site.yml` | Despliega documentación a Pages y Vercel. | Excluir: servicios y credenciales Nous. |
| `desktop-bundle-smoke.yml` | Prueba paquetes de Hermes Desktop. | Excluir: ZAUR no incorpora Desktop upstream. |
| `desktop-bundled-release.yml` | Construye y publica paquetes firmados de Desktop, Windows Store y Termux. | Excluir íntegramente: publicación, secretos y credenciales de firma. |
| `docker.yml` | Prueba y publica imágenes de Hermes en Docker Hub. | Se adaptó solo build y smoke: Dockerfiles ZAUR linux/amd64 y linux/arm64, sin Blacksmith, login ni push. |
| `docs-search-monitor.yml` | Monitoriza búsqueda del sitio de documentación tras despliegues. | Excluir: Algolia, navegador y sitio upstream. |
| `docs-site-checks.yml` | Compila y comprueba Docusaurus. | Excluir: sitio upstream inexistente en ZAUR. |
| `e2e-desktop-core.yml` | E2E de Electron Desktop. | Excluir: producto no incorporado. |
| `e2e-desktop-update.yml` | E2E de actualización de Electron Desktop. | Excluir: producto no incorporado. |
| `e2e-desktop.yml` | E2E Desktop general; el orquestador upstream lo tiene desactivado (`if: false`). | Excluir. No convertir una ruta desactivada en una comprobación ZAUR. |
| `install-e2e-macos-run.yml` | Prueba instaladores y paquetes firmados en macOS. | Usar solo como referencia para pruebas nativas futuras; no reutilizar el flujo firmado. |
| `install-e2e-red.yml` | Registra fallos de instalación en un issue. | Excluir: muta issues y depende del tracker de releases. |
| `install-e2e-run.yml` | Instala y actualiza Hermes en un runner. | Reutilizar casos de idempotencia/actualización como ideas; probar `install.sh` de ZAUR en VM Linux desechable. |
| `install-e2e-windows-run.yml` | Prueba instalación y actualización Windows. | Excluir: Windows no es plataforma objetivo. |
| `install-e2e.yml` | Orquesta pruebas sobre tags de versiones publicadas en varias plataformas. | No copiar: el instalador local de ZAUR debe probar el árbol del PR y no descargar releases Hermes. |
| `js-autofix.yml` | Corrige archivos y crea/actualiza PR automáticamente. | Excluir: modifica el repositorio y usa GitHub App/token con escritura. |
| `js-tests.yml` | Comprueba los workspaces frontend de Hermes. | No trasladar: ZAUR aún no tiene interfaz propia que probar. |
| `label-rerun.yml` | Reejecuta workflows al etiquetar un PR. | Excluir: da `actions: write` y añade automatización innecesaria. |
| `lint.yml` | Ruff, ty y comprobaciones estáticas del repositorio Hermes. | Adaptar solo Ruff/tipado si están en el entorno de ZAUR; no copiar sus guardas ligadas a layout Hermes. |
| `live-providers.yml` | Hace llamadas a Anthropic, Gemini, Nous, OpenAI, OpenRouter y xAI. | Excluir expresamente: requiere API keys y contradice la política de inferencia exclusivamente local. |
| `nix.yml` | Comprueba empaquetado Nix. | Excluir: Nix no es la plataforma elegida. |
| `osv-scanner.yml` | Escanea locks con OSV en una ejecución programada y publica SARIF. | Se usa el CLI oficial OSV-Scanner fijado por digest para escaneo bloqueante de dependencias y resumen de licencias; sin Action, SARIF ni permisos extra. |
| `plugin-catalog-ci.yml` | Valida estructura y origen de plugins del catálogo. | Excluir: catálogo de Hermes no adoptado. |
| `pm-bundle.yml` | Compila y prueba el paquete de gestión Hermes en varias plataformas. | Excluir: empaquetador Hermes específico. |
| `remote-backends.yml` | Prueba backends de terminal SSH y Docker contra servicios reales. | Excluir: función remota innecesaria para ZAUR y dependiente de infraestructura. |
| `repo-guards.yml` | Ejecuta guardas de contribuciones, locks, rutas, código, blobs y seguridad de Hermes. | Auditar cada regla por separado; conservar solo controles que respondan a una regla ZAUR. |
| `rust-tests.yml` | Prueba el instalador Tauri/Rust. | Excluir: no existe componente Rust equivalente en ZAUR. |
| `sandbox-image.yml` | Construye, prueba y publica la imagen Docker Desktop Hermes. | Excluir: imagen y publicación Nous, Docker Hub y evento `workflow_run`. |
| `skills-index-freshness.yml` | Monitoriza el índice upstream y puede abrir issues. | Excluir: índice y GitHub App de Nous. |
| `skills-index.yml` | Genera índice de skills y despacha el despliegue. | Excluir: sitio e índice upstream; además tiene `actions: write`. |
| `stable-release-publication.yml` | Reconcilia y publica artefactos de releases fallidas/completadas. | Excluir: R2, Docker Hub, Store y permisos de escritura. |
| `stable-release.yml` | Orquesta la publicación Hermes en plataformas y registros. | Excluir íntegramente: releases, tags, firmas, credenciales y permisos elevados. |
| `termux-verify.yml` | Comprueba el paquete Termux y accede a artefactos R2. | Excluir: plataforma e infraestructura no objetivo; contiene secreto de R2. |
| `tests-os.yml` | Ejecuta subconjuntos OS-specific, con macOS y Windows. | Se incorporó macOS ARM64 para tests portables y Linux AMD64; no se trasladó Windows ni Blacksmith. |
| `tests.yml` | Ejecuta la suite Python Hermes, E2E, tmux y pruebas de actualización. | Se reutiliza `scripts/run_tests.sh` con regresiones runtime seleccionadas; no se instalan extras comerciales ni se ejecutan suites live/E2E ajenas. |
| `windows-bundle-sdk.yml` | Descarga y comprueba SDKs de empaquetado Windows. | Excluir: Windows Desktop. |
| `windows-desktop-attach-e2e.yml` | E2E de Desktop Windows conectado a gateway. | Excluir: UI no incorporada. |
| `windows-install-update-e2e.yml` | E2E del instalador y actualización Windows. | Excluir: Windows no es plataforma objetivo. |
| `windows-venv-e2e.yml` | E2E del entorno virtual Windows en vivo. | Excluir: Windows y runner específico. |

### Qué aporta valor de pruebas

1. De `tests.yml`: descubrir suites y regresiones Hermes relevantes al modificar el motor. La tarea upstream instala extras de proveedores comerciales y otros extras (`anthropic`, `bedrock`, `mistral`, `fal`, `modal`, `daytona`, `parallel-web`, `keychain`) y usa herramientas de runner; no se deben trasladar completos a un CI que valida ZAUR local-first.
2. De `lint.yml`: la combinación Ruff y tipado como controles Python si esas herramientas forman parte del lock de ZAUR. Las comprobaciones específicas de nombres internos Hermes no aplican automáticamente.
3. De `tests-os.yml`: separar casos portátiles de los específicos de plataforma. ZAUR requiere macOS ARM64 para desarrollo, Linux AMD64 para producción y contenedores Linux para ambas arquitecturas; no requiere Windows.
4. De `repo-guards.yml`: inventariar reglas que puedan mapearse a invariantes ZAUR (por ejemplo secretos, lockfiles, cambios en configuración sensible y archivos accidentales). No copiar decenas de guardas de Hermes por inercia.
5. De `docker.yml`: mantener el build y smoke testing como validación sin credenciales de registro. La publicación upstream no es reutilizable.
6. De `osv-scanner.yml`: se reutiliza el propósito de escaneo de locks; el CI ZAUR corre en PR y no pide `security-events: write`. OSV también genera resumen de licencias, no una aprobación legal automática.
7. De `install-e2e*.yml`: extraer escenarios de instalación, actualización e idempotencia. Reescribirlos con instaladores ZAUR y fixtures locales; no usar `curl | bash` upstream ni consumir releases de Hermes.

## Acciones locales y otras configuraciones eliminadas de `engine/.github/`

### Acciones compuestas locales

Hay once directorios de acciones compuestas: `build-termux-deb`, `check-clean-worktree`, `desktop-build-cache`, `detect-changes`, `e2e-screen-record`, `get-app-token`, `nix-setup`, `plugin-validate`, `retry`, `setup-pm` y `setup-windows-build-deps`. Las acciones de Termux/Desktop/Nix/plugins/Windows y `setup-pm` dependen del empaquetado, herramientas o infraestructura Hermes. `get-app-token` genera tokens GitHub App con clave privada y debe descartarse.

`detect-changes` está acoplada a los paths y lanes de Hermes. `check-clean-worktree` y `retry` son pequeñas, pero no hacen falta para arrancar ZAUR. En particular, `retry` ejecuta la entrada recibida mediante `bash -c`; no incorporarla como helper genérico. Mejor mantener comandos explícitos en el workflow hasta que exista una necesidad repetida y segura.

La poda deja obsoletas las pruebas upstream que inspeccionan workflows/acciones directamente, incluidas suites bajo `engine/tests/ci/`, `engine/tests-js/setup-pm-cache.test.mjs` y `engine/tests-js/setup-pm-post.test.mjs`. No se borraron: el runner de ZAUR no ejecuta `just test-all` ni esas suites de CI/release porque verifican automatizaciones que ya no están en el árbol. Se conserva `scripts/run_tests.sh` y se ejecutan subconjuntos runtime de agente, aprobaciones, cron, gateway, SQLite, seguridad y herramientas. La regresión de ZAUR comprueba la ausencia de `.github` anidado.

### Configuración GitHub adicional

| Archivo | Observación | Disposición implementada |
| --- | --- | --- |
| `engine/.github/dependabot.yml` | Revisa semanalmente GitHub Actions; requiere commits SHA completos y agrupa actualizaciones menores/parche. Declara etiquetas Blacksmith para actionlint y no agenda bumps de locks de aplicación. | Eliminado. Se creó `.github/dependabot.yml` semanal en la raíz y se agrupan minor/patch; SHA nuevos requieren revisión de versión/tag. |
| `engine/.github/actionlint.yaml` | Declara más de una docena de labels de runners Blacksmith/Windows. | Eliminado. ZAUR valida workflows con actionlint descargado por URL+SHA-256 en runner GitHub-hosted y no copia esa allowlist. |
| `engine/.github/CODEOWNERS` | Todas las revisiones pertenecen a `@NousResearch/hermes-agent-core`. También cubre herramientas, locks y flujos privilegiados. | Eliminado; no se inventó un propietario/usuario ZAUR no establecido. |
| `engine/.github/ISSUE_TEMPLATE/config.yml` | Enlaza Security Advisories, Discord, documentación y guía de contribución de Nous. | Eliminado; no se reutilizan destinos ni contactos de Nous. No se inventó contacto de seguridad para formularios. |
| `engine/.github/ISSUE_TEMPLATE/{bug_report,feature_request,setup_help}.yml` | Formularios de Hermes y Desktop. | Eliminados; se difieren formularios propios hasta decidir contacto y flujo de soporte. |
| `engine/.github/PULL_REQUEST_TEMPLATE.md` | Plantilla de contribución Hermes. | Eliminada; reemplazada por `.github/PULL_REQUEST_TEMPLATE.md` de ZAUR. |
| `engine/.github/blob-size-allowlist.txt` y `engine/.github/scripts/run-workspace-checks.mjs` | Allowlist y helper para estructura del monorepo Hermes. | Eliminados; no responden a un requisito ZAUR. |

Los workflows y acciones locales examinados no tenían avisos de licencia independientes. `engine/LICENSE` y notices del motor se conservan. No se copió ninguna acción compuesta ni helper protegido; `THIRD_PARTY_NOTICES.md` enumera las nuevas Actions y OSV CLI usados en CI.

### Dependencias de configuración internas

Los workflows upstream usaban referencias a acciones/workflows locales y no eran portables al copiarlos. `engine/.github/` ya se eliminó. Las suites Hermes de CI/release siguen en `engine/tests/`, pero no se ejecutan como regresiones runtime ZAUR. La poda no modifica el loop de agente. Las rutas de release upstream ya no tienen sus workflows y no se consideran operativas.

El README de workflows describe `All required checks pass (v2)` como el único check obligatorio de Hermes; la regla de protección vive en la configuración remota, no en los archivos inspeccionados. No se consultó ni modificó la regla remota de ZAUR.

## Permisos, secretos y procesos externos

### Hallazgos de seguridad

- No se encontró ninguna declaración de evento `pull_request_target:` en los 48 workflows. Dos workflows contienen la cadena como condición para no ejecutar ciertas operaciones en ese tipo de evento; eso no los configura con ese trigger.
- Sí hay cuatro workflows con `workflow_run:`: `ci-review-comment.yml`, `docs-search-monitor.yml`, `sandbox-image.yml` y `stable-release-publication.yml`. `workflow_run` obtiene el contexto/permisos del repositorio base y puede leer artefactos de otra ejecución; GitHub advierte que esos artefactos deben tratarse como datos no confiables y que no se debe ejecutar código del PR en ese contexto. [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).
- `ci.yaml` declara `pull-requests: write` a nivel de workflow. El job `detect` ejecuta la acción local `detect-changes` y no declara permisos de job más estrechos. Aunque el workflow no declara secretos de proveedor, el token disponible a esa acción tiene un alcance de escritura superior al necesario para calcular paths. El agregador `all-checks-pass` sí reduce permisos a `contents: read` y `actions: read`. Para ZAUR, `contents: read` debe ser el máximo global; separar cualquier comentario/escritura futura en un job fiable, estrecho y que no ejecute código del PR.
- `ci-review-comment.yml` tiene permiso de comentario en PR desde un workflow `workflow_run`, consume estado/artefactos de otro workflow y filtra PRs de fork. No portar esta automatización. Los artefactos y los textos de commit/PR se deben validar como entrada no confiable si una integración equivalente se necesitara.
- `canary-e2e.yml` y `label-rerun.yml` incluyen permisos de escritura (`pull-requests`, `security-events` o `actions`). `catalog-core-imports.yml`, `catalog-dead-repos.yml`, `js-autofix.yml` y `skills-index*.yml` pueden usar GitHub App y escribir contenido, PR, issue o despachar workflows. No hay motivo de ZAUR para concederlos.
- `stable-release.yml`, `stable-release-publication.yml`, `desktop-bundled-release.yml`, `canary-release.yml`, `bootstrap-installer-build.yml`, `deploy-site.yml`, `docker.yml`, `sandbox-image.yml` y `termux-verify.yml` concentran permisos de publicación/OIDC y credenciales. Son automatización de Nous y quedan fuera.

### Secretos/servicios detectados

| Grupo de workflows | Recursos que aparecen en YAML | Decisión |
| --- | --- | --- |
| `live-providers.yml` | Claves Anthropic, Gemini, Nous, OpenAI, OpenRouter y xAI. | Prohibido en CI ZAUR. No llamadas IA cloud. |
| `docker.yml`, `sandbox-image.yml`, releases | Usuario/token Docker Hub. | Sin login ni publicación en jobs de PR. |
| Archivo/release/canary/Termux | Cloudflare R2 account/access/secret keys. | No usar R2 ni infraestructura de release. |
| `catalog-*`, `skills-index*`, `js-autofix.yml`, `deploy-site.yml` | `APP_PRIVATE_KEY` para GitHub App. | No incorporar GitHub App ni acciones que muten el repositorio. |
| `deploy-site.yml` | Hook Vercel y `pages: write`, `id-token: write`. | Excluir despliegues de sitio. |
| `bootstrap-installer-build.yml`, `desktop-bundled-release.yml` | Apple API key, certificado/contraseña de firma, Azure OIDC/Trusted Signing. | Excluir firma de binarios upstream. |
| `desktop-bundled-release.yml`, stable publication | Credenciales de Microsoft Store y clave/pasphrase GPG de Termux. | Excluir. |
| CI/review/OSV/release | `GITHUB_TOKEN` y permisos para PR, actions, packages, issues, Pages, seguridad, release y OIDC. | No pasar `secrets: inherit`; conceder acceso mínimo por job. |

También hay runners Blacksmith (`blacksmith-*`) y acciones de su organización, además de R2, Azure, Docker Hub, Pages/Vercel, Algolia, Microsoft Store y servicios Apple. Son dependencia de hosting/cuenta ajena; copiarlos provocaría workflows fallidos o una incorporación accidental de servicios y secretos no aprobados.

## Versionado upstream auditado y pins actuales de ZAUR

Las tablas siguientes conservan la revisión histórica de referencias encontradas en los 48 workflows upstream y en el workflow root anterior. No describen el sistema actual de ZAUR. Fijar SHA completo impide que un tag se mueva, pero hace falta verificar que corresponde al repositorio/tag esperado y conservar el comentario de release. GitHub recomienda comprobar el SHA oficial y limitar `GITHUB_TOKEN` al mínimo. [Secure use](https://docs.github.com/en/actions/reference/security/secure-use) · [Using pre-written actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/find-and-customize-actions).

| Acción externa | SHA o versiones encontradas en `engine/.github/` | Nota de revisión |
| --- | --- | --- |
| `actions/cache` (`cache`, `restore`, `save`) | `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` — `v6.1.0` | Pin completo; la release v6.1.0 aparece como actual en la documentación consultada. |
| `actions/checkout` | `f548e57e544e1ff5a4c46bf1e1b8685f8e4a348a` — comentario `v7.0.1` | Pin completo, pero el comentario no coincide con la etiqueta; revisar detalle abajo. |
| `actions/create-github-app-token` | `bcd2ba49218906704ab6c1aa796996da409d3eb1` — `v3.2.0` | Solo en `get-app-token`; no reutilizar la acción ni su clave. |
| `actions/deploy-pages` | `368f82528645a54fb793d4d04e342629a3f51346` — `v5.0.1` | Solo despliegue upstream. |
| `actions/download-artifact` | `3e5f45b2cfb9172054b4087a40e8e0b5a5461e7c` — `v8.0.1` | SHA completo; existe v8.0.2. |
| `actions/github-script` | `3a2844b7e9c422d3c10d287c895573f7108da1b3` — `v9.0.0` | Utilizado por automatización upstream, no necesario en ZAUR. |
| `actions/setup-node` | `820762786026740c76f36085b0efc47a31fe5020` — `v7.0.0` | Existe v7.1.0. |
| `actions/setup-python` | `5fda3b95a4ea91299a34e894583c3862153e4b97` — `v7.0.0` | Existe v7.1.0. |
| `actions/upload-artifact` | `043fb46d1a93c77aae656e7c1c64a875d1fc6a0a` — `v7.0.1`; `ea165f8d65b6e75b540449e92b4886f43607fa02` — `v4` | Hay una referencia v4 vieja en `js-autofix.yml`; no trasladarla. La v7.0.1 tiene actualización v7.0.2. |
| `actions/upload-pages-artifact` | `fc324d3547104276b827a68afc52ff2a11cc49c9` — `v5.0.0` | Solo despliegue Pages. |
| `astral-sh/setup-uv` | `fac544c07dec837d0ccb6301d7b5580bf5edae39` — `8.2.0` | Hay releases posteriores; v10.4.2 el 3-12-2026. |
| `azure/login` | `f5d393ae46f8fde4be8b75f32e3fc50e654ad0ca` — `v3.0.1` | Solo firma/publicación upstream. |
| `cachix/cachix-action` | `1eb2ef646ac0255473d23a5907ad7b04ce94065c` — `v17` | Nix, no plataforma ZAUR. |
| `cachix/install-nix-action` | `630ae543ea3a38a9a4166f03376c02c50f408342` — `v31.11.0` | Nix, no plataforma ZAUR. |
| `DeterminateSystems/nix-installer-action` | `ef8a148080ab6020fd15196c2084a2eea5ff2d25` — `v22` | Nix, no plataforma ZAUR. |
| `docker/login-action` | `4907a6ddec9925e35a0a9e82d7399ccc52663121` — `v4.1.0` | Solo login de publicación; no usar en PRs. |
| `docker/setup-buildx-action` | `8d2750c68a42422c14e847fe6c8ac0403b4cbd6f` — comentario `v3` | SHA completo, pero comentario no indica parche. La serie v4 tiene release v4.4.1. |
| `google/osv-scanner-action` reusable workflow | `9a498708959aeaef5ef730655706c5a1df1edbc2` — `v2.3.8` | Revisar permisos SARIF antes de una eventual adopción. |
| `ludeeus/action-shellcheck` | `00cae500b08a931fb5698e11e79bfbd38e612a38` — `v2.0.0` | Se usa en upstream; root actual instala ShellCheck desde apt. |
| `microsoft/microsoft-store-apppublisher` | `cc9910a8d59f2eb55cbb83df0a3800cf3b5300e0` — `v1.4` | Solo publicación Windows Store. |
| `nix-community/cache-nix-action` | `7df957e333c1e5da7721f60227dbba6d06080569` — `v7` | Nix, no plataforma ZAUR. |
| `useblacksmith/build-push-action` | `9b0579bbec7a6cad2f171596c57e7ac1e7658850` — `v2` | Acción del proveedor de runners; no trasladar. |
| `useblacksmith/checkout` | `25227e61ff9dafe400e22fa487b673eac4e4409a` — `v1` | Acción del proveedor de runners; no trasladar. |
| `useblacksmith/setup-docker-builder` | `19215110ab936351210feebdfa5b440b4493e184` — `v2` | Acción del proveedor de runners; no trasladar. |

La tabla agrupa tres referencias `actions/cache/{cache,restore,save}` bajo el mismo SHA y las dos versiones de `upload-artifact`; de ahí las 27 referencias concretas y 24 proyectos/targets.

| Referencia/versionado local | Estado observado al 6-12-2026 | Acción antes de reutilizar |
| --- | --- | --- |
| `actions/checkout` en `engine/`: `f548e57… # v7.0.1` | La publicación oficial `v7.0.1` apunta al prefijo `3d3c42e`; el SHA local `f548e57` es un commit posterior en la rama principal, hijo de `3d3c42e`. El SHA es inmutable, pero el comentario no identifica el código de la etiqueta publicada. | Verificar el commit completo en el repositorio oficial y fijar tag+SHA o documentar que se sigue un commit de rama. [Release v7.0.1](https://github.com/actions/checkout/releases) · [Commit f548e57](https://github.com/actions/checkout/commit/f548e57). |
| `actions/setup-node@… # 7.0.0` | Hay `v7.1.0` oficial. | Actualizar con SHA oficial, tras revisar breaking changes y runtime. [Releases](https://github.com/actions/setup-node/releases). |
| `actions/setup-python@… # v7.0.0` | Hay `v7.1.0` oficial. | Actualizar y probar el flujo de instalación Python. [Releases](https://github.com/actions/setup-python/releases). |
| `astral-sh/setup-uv@… # 8.2.0` | La release oficial más reciente encontrada es `v10.4.2` (3 dic 2026). | Revisar cambios de descarga/mirror y fijar un SHA verificado. [Releases](https://github.com/astral-sh/setup-uv/releases). |
| `actions/upload-artifact@… # v7.0.1` | Existe `v7.0.2`. | Actualizar si ZAUR necesita artefactos. [Release v7.0.2](https://github.com/actions/upload-artifact/releases). |
| `actions/download-artifact@… # v8.0.1` | Existe `v8.0.2`. | No introducir descarga de artefactos salvo necesidad; al usarla, revisar origen, nombre y contenido. [Releases](https://github.com/actions/download-artifact/releases). |
| Root: `actions/checkout … # v4.2.2` | La release oficial actual consultada es `v7.0.1`. | Renovar la acción raíz; comprobar el runner mínimo y las nuevas protecciones de PR antes de merge. [Releases](https://github.com/actions/checkout/releases). |
| Root: `docker/setup-buildx-action … # v3.10.0` | Hay release de la serie v4; la más reciente localizada es `v4.4.1`. | Actualizar SHA y validar construcción con ambos targets. [Releases](https://github.com/docker/setup-buildx-action/releases). |
| Root: `docker/setup-qemu-action … # v3.6.0` | La documentación oficial presenta la serie v4. | Actualizar SHA y mantener QEMU antes de Buildx. [Repositorio/uso](https://github.com/docker/setup-qemu-action). |
| `docker/login-action`, Azure, Nix, OSV, Pages y Blacksmith | Los SHA existentes no bastan para afirmar vigencia o idoneidad. Algunos solo sirven para publicar o para runner Blacksmith. | No trasladarlos hasta revisar necesidad, dueño, versión, dependencias, licencia y permisos del job. |

### Actions incluidas en ZAUR

| Action | Release | SHA de release revisado | Uso |
| --- | --- | --- | --- |
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5ba805825da76410c181273ba90b1` | Checkouts sin credenciales persistentes |
| `actions/setup-python` | `v7.1.0` | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | Python 3.13 |
| `astral-sh/setup-uv` | `v10.4.2` | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` | uv `0.13.12` |
| `docker/setup-qemu-action` | `v4.3.0` | `1f40c72289eff860ee54a304f1438e3cff362e0a` | ARM64 emulado |
| `docker/setup-buildx-action` | `v4.4.1` | `f87e5991a6d7451dcb8d9637bfbc97413f497069` | Build/test de imágenes |

`scripts/validate_github_policy.py` rechaza versiones o SHA no revisados. Dependabot abre actualizaciones, pero cualquier pin nuevo debe revisarse y aprobarse modificando esa allowlist. La validación no consulta configuración remota ni rama protegida. Los contenedores OSV-Scanner y la descarga de actionlint se fijan respectivamente por OCI digest y SHA-256, sin invocar Actions externas adicionales.

Dependabot puede actualizar referencias GitHub Actions fijadas por SHA si el comentario de versión está en la misma línea; la configuración upstream ya sigue ese patrón. GitHub también indica que los SHA que no corresponden a una etiqueta pueden terminar actualizándose al commit más reciente en lugar de la release esperada. [Configuración de Dependabot](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/auto-update-actions) · [Ecosistemas soportados](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories).

## Compatibilidad implementada y validación pendiente

| Ruta de validación | Runner/plataforma | Aceptación propuesta |
| --- | --- | --- |
| Checks nativos | `ubuntu-24.04` AMD64 y `macos-15` ARM64 | unittest ZAUR, Ruff/tipado, dry-run de `./install.sh` en ambas plataformas; el subset Hermes de regresión corre en Linux. YAML/actionlint/Compose, ShellCheck, auditoría config y secretos corren en Ubuntu. |
| Imagen dev/test `linux/amd64` | Docker Buildx en runner hosted Ubuntu | Build de los tres Dockerfiles y smoke Compose con UID/no-root, health, rootfs RO, capabilities, puertos, red interna, rutas host, mock y persistencia. |
| Imagen dev/test `linux/arm64` | Buildx + QEMU en runner hosted Ubuntu | Build y smoke runtime; inspección de arquitectura de imagen y `uname` bajo emulación. No demuestra rendimiento ARM64 nativo. |
| Dependencias/licencias | OSV-Scanner v2.7.1 en runner hosted Ubuntu | Scan recursivo del árbol y resumen de licencias. No es aprobación legal ni SBOM completo del artefacto final. |
| Instalación productiva | VM Linux Mint 22.3/Ubuntu 24.04 AMD64 | Pendiente: instalación idempotente, update/rollback, backup/restore, reboot, systemd/AppArmor y desinstalación. Docker no sustituye esta prueba. |

La referencia oficial de runners consultada indica `macos-15` como Apple Silicon ARM64 y `ubuntu-24.04-arm` como Linux ARM64; en repos privados esas máquinas tienen menos recursos que los runners grandes y consumen minutos facturables. La ejecución en un runner hosted M1 valida ARM64/macOS, no la GPU M5 ni Ollama Metal. [Especificación oficial de runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

## Estructura única implementada en la raíz

La única configuración actual es:

```text
.github/
├── workflows/
│   └── quality.yml       # único workflow de checks, matrices y sin publicación
├── dependabot.yml        # actualizaciones semanales de Actions
└── PULL_REQUEST_TEMPLATE.md
```

No se copiaron acciones compuestas, CODEOWNERS ni formularios de issues. Se evita inventar identidad de propietarios o contacto de seguridad. Las ejecuciones usan runners hosted, sin acceso a Ollama personal, cuentas ni secretos.

## Checks estables propuestos para protección de `main`

Checks resultantes de los jobs actuales. Ninguna regla de protección remota se configuró en esta fase.

1. **`Policy and scripts`** — actionlint, YAML, pins SHA aprobados, permisos, no workflows prohibidos, layout root-only, Bash/ShellCheck, config, scanner de secretos y Compose estático.
2. **`Native tests (Linux AMD64)`** — Ruff y ty, tests ZAUR, dry-run instalador y regresiones Hermes seleccionadas.
3. **`Native tests (macOS ARM64)`** — Ruff y ty, tests ZAUR y dry-run; sin Ollama ni modelos.
4. **`Dependencies and licenses`** — vulnerabilidades OSV y resumen de licencias.
5. **`Containers (linux/amd64)`** y **`Containers (linux/arm64)`** — build y smoke Compose de cada arquitectura.

Mint/systemd real y el endurance de 72 h son gates de producción separados. CI no conecta Gmail/Outlook/Telegram/GitHub personal, no usa API comercial de IA, no consulta Ollama del desarrollador y no recibe secretos. OSV envía nombres/versiones/ecosistemas de paquetes a OSV.dev/deps.dev; no envía source code ni secretos.

## Resultado y límites de validación

- Eliminada `engine/.github/` con 73 archivos y 726.939 bytes físicos a partir de la línea base capturada antes de borrar. La eliminación es delta propio de ZAUR, no un reclamo de integridad upstream.
- Se incorpora una única carpeta raíz con un workflow, Dependabot y plantilla PR. El check de regresión es `tests/test_github_layout.py` junto a `scripts/validate_github_policy.py`.
- Comprobaciones reutilizadas: Ruff del workflow de lint, `scripts/run_tests.sh` con subset runtime de `tests.yml`, matriz por plataforma inspirada en `tests-os.yml`, Buildx/smoke de `docker.yml`, escaneo OSV del objetivo `osv-scanner.yml` y casos dry-run/idempotencia de `install-e2e*.yml`.
- Descartadas: 48 automatizaciones upstream de release/publicación, comentarios, apps GitHub, despliegues, índices y catálogo, servicios comerciales, Blacksmith, Desktop/Webapp/Dashboard, Nix, Windows/Termux, firmas y artefactos Nous. Ningún workflow de publicación se trasladó.
- No se ejecutó acción en GitHub ni se cambiaron settings/branch protection. La validación de este workspace no afirma que los workflows pasen en GitHub. actionlint/ShellCheck/Ruff/ty faltan localmente; el daemon Docker y cinco tests con sockets están bloqueados por el sandbox. `pytest` está disponible, pero el workflow usa `unittest`. El detalle está en `testing-and-ci.md`.
- Gitleaks `v8.30.1` no se incorporó: la revisión oficial encontró una regresión reportada en la que el binario puede terminar con código 0 sin detectar credenciales. ZAUR conserva el escáner probado `scripts/check_secrets.py`, con separación explícita entre fuentes propias y fixtures/documentación de Hermes; el límite se documenta y se cubre con tests.

## Fuentes oficiales consultadas

- GitHub Actions: [ubicación de workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows), [seguridad de uso](https://docs.github.com/en/actions/reference/security/secure-use), [runners hosted](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
- GitHub Dependabot: [actualización de acciones](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/auto-update-actions), [ecosistemas admitidos](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories).
- Repositorios/release pages de las acciones: [checkout](https://github.com/actions/checkout/releases), [setup-node](https://github.com/actions/setup-node/releases), [setup-python](https://github.com/actions/setup-python/releases), [setup-uv](https://github.com/astral-sh/setup-uv/releases), [upload-artifact](https://github.com/actions/upload-artifact/releases), [download-artifact](https://github.com/actions/download-artifact/releases), [Buildx](https://github.com/docker/setup-buildx-action/releases), [QEMU](https://github.com/docker/setup-qemu-action).
- Releases/commits verificados que se fijan en ZAUR: [checkout v7.0.1](https://github.com/actions/checkout/commit/3d3c42e5aac5ba805825da76410c181273ba90b1), [setup-python v7.1.0](https://github.com/actions/setup-python/commit/6d4fd22b20465ccc0f7354476588e8df7c9ca0e0), [setup-uv v10.4.2](https://github.com/astral-sh/setup-uv/commit/36300bab3f61b84e19f32b6bd26b7897f3c7e951), [Buildx v4.4.1](https://github.com/docker/setup-buildx-action/commit/f87e5991a6d7451dcb8d9637bfbc97413f497069), [QEMU v4.3.0](https://github.com/docker/setup-qemu-action/commit/1f40c72289eff860ee54a304f1438e3cff362e0a).
- Herramientas de seguridad: [OSV-Scanner v2.7.1 y digest publicado](https://github.com/google/osv-scanner/pkgs/container/osv-scanner/versions?filters%5Bversion_type%5D=tagged), [documentación de escaneo de licencias](https://github.com/google/osv-scanner/blob/main/docs/license-scanning.md), [actionlint v1.7.12](https://github.com/rhysd/actionlint/releases/tag/v1.7.12).
- Se descartó Gitleaks `v8.30.1` tras revisar su [regresión de detección reportada](https://github.com/gitleaks/gitleaks/issues/2170) y el estado del [tag separado de la rama principal](https://github.com/gitleaks/gitleaks/issues/2086); no se fijó un scanner cuya detección no se pudo validar localmente.

