<p align="center">
  <img src="assets/brand/github/avatar.png" alt="" width="112" height="112">
</p>

<h1 align="center">ZAUR</h1>

<p align="center"><strong>Asistente personal local y autohospedado</strong></p>

ZAUR es un asistente autohospedado en desarrollo, basado en Hermes Agent y diseñado para inferencia local. Esta versión prepara configuración, instalación, servicios Linux, entorno Compose de pruebas y copias cifradas. No incluye conectores personales ni una aplicación web propia.

## Estado de esta versión

- Hermes Agent `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`; la comparación de contenido upstream pasa en snapshot limpio actual. La firma del tag no es verificable.
- Hermes Desktop/Electron y Nix node-gyp innecesarios se quitaron; el renderer Webapp upstream se conserva para su evaluación futura. Ningún frontend Hermes ni asset de marca se reutiliza como interfaz ZAUR.
- ZAUR Web será exclusivamente local: sin LAN/Internet, túneles, proxies externos ni Tailscale. La auditoría integral y el periodo de validación de 72 horas siguen bloqueantes antes de producción/publicación.
- Evidencia, comandos y límites exactos en [testing-and-ci.md](docs/testing-and-ci.md); procedencia, riesgos y licencias en los documentos de investigación.
- Código probado: commit `4e6e77cc991ab60af1ed44de28f2214df99a07f4`; HEAD posterior contiene solo documentación y housekeeping de caché, sin cambios de runtime. La suite raíz pasó **297 pruebas y 172 subpruebas**; las pruebas dirigidas de memoria/aprobación/provider pasaron **77/77**, el CLI administrativo **18/18** y el guard de caché **6/6**. Evidencia persistente en `.zaur/dev-evidence/20261213T-memory-stability-post-4e6e77cc/`.
- Fase 1B — Simplificación del motor completada para infraestructura de desarrollo. CI hosted no se volvió a ejecutar para el estado actual. No se hizo push durante esta revisión.
- Fase 1C — Inferencia local real continúa parcial. La imagen `sha256:21df3d36…3370ffdf` aisló el Engine (UID 10001, rootfs RO, red `none`, 4 GiB, 2 CPU, 128 PID). Qwen 3.5 4B respondió mediante ZAUR; el contexto efectivo fue 4096. La respuesta textual se transmitió en vivo (21 deltas; primer texto 2,228 s; fin 3,034 s). Se validó el tool call sintético `zaur_test_add(17,25) → 42` y una respuesta auxiliar de Hermes validada por JSON Schema live con Qwen.
- La memoria sintética usa SQLite y FTS5 léxico, no búsqueda semántica. El perfil normal no permite writes; el perfil de pruebas opt-in permite añadir y una operación individual `patch/remove` fijada a la entrada y digest que el operador revisó. La atomicidad, recuperación y límites tienen pruebas unitarias, pero patch/remove no se repitieron con el modelo en la imagen exacta de `4e6e77cc` porque Docker no tenía daemon activo.
- Ollama `0.40.21` se ejecutó temporalmente desde un archivo oficial verificado por SHA-256, con cloud desactivado y listener loopback. El inventario confirmó `qwen3.5:4b` (digest `7f3251fa…bc7f2d13`, `nvfp4`) ya presente; no se descargó ni se cargó un modelo en esta repetición. La inferencia ZAUR→Engine no se repitió porque Docker Desktop estaba detenido.
- OSV posterior a regenerar SPDX PNPM: 12 ocurrencias/11 grupos; diez del placeholder local `hermes-agent==0.0.0` y un advisory real bajo en `minimatch@11.0.9`. `11.0.10` queda bajo cuarentena PNPM hasta 2026-12-14 19:39 UTC. Licencias, assets y SBOM de distribución siguen pendientes; la redistribución general no está aprobada.
- Fase 1A — Incorporación de Hermes sigue parcial por avisos, licencias, inventario de distribución y CI hosted. Fase 2 — Confinamiento y operación no iniciada.
- ZAUR no incorporará WhatsApp; Telegram sigue previsto para la Fase 4. Fase 2 no se ha iniciado formalmente. La auditoría integral y la validación de 72 horas siguen bloqueantes antes de producción/publicación.
- Evidencia, comandos y límites exactos en [testing-and-ci.md](docs/testing-and-ci.md); procedencia, riesgos y licencias en los documentos de investigación.

## Requisitos

| Entorno | Requisitos |
| --- | --- |
| macOS de desarrollo | Apple Silicon o Intel, Git, Python 3; Ollama opcional y ejecutándose en `127.0.0.1:11434` para inferencia real |
| Docker de desarrollo | Docker Engine/Desktop y Compose v2; Ubuntu 24.04 fijado, ARM64 o AMD64 |
| Linux nativo experimental | Ubuntu 24.04 o Linux Mint 22.3, systemd, AMD64 o ARM64; requiere privilegios para instalar servicios |

Las pruebas, comandos y limitaciones están en [testing-and-ci.md](docs/testing-and-ci.md). La conversación actual ZAUR→Ollama está demostrada; no confundir sus resultados con la suite Compose mock ni con validación Linux nativa.

## Uso en Docker

El Dockerfile instala Hermes en `hermes-builder`; la imagen final copia el runtime y sus artefactos fijados, no el árbol fuente ni las interfaces excluidas. Build y smoke de las tres imágenes pasaron en ARM64 y AMD64 emulado. El modo `mock` no ejecuta modelo; el intento con Ollama real falló en health 503 por loopback del host. Es prueba Docker Desktop de desarrollo, no Linux nativo, AMD64 físico ni aislamiento del host.

```bash
./zaur dev up mock       # proxy de inferencia simulado; no ejecuta un modelo
./zaur dev smoke         # consulta de prueba contra el simulador
./zaur dev chat          # denegado por locked-v1; todavía no hay interfaz de chat ZAUR
./zaur dev status
./zaur dev logs
./zaur dev stop          # detiene los contenedores
./zaur dev down          # elimina contenedores/red; conserva volúmenes
./zaur dev rebuild       # reconstruye las imágenes
./zaur dev audit-tools   # muestra herramientas efectivas de Hermes
```

`./zaur dev` sigue siendo el perfil Compose de compatibilidad/mock y su chat ordinario permanece cerrado. Para inferencia experimental por ZAUR Engine en macOS, usa `./zaur macos`; no abras el bind de Ollama a la LAN.

## Instalación nativa

El runtime experimental de macOS usa Docker para aislar Hermes y un broker stdio de host hacia Ollama loopback; no instala Hermes globalmente ni modifica el inicio automático del sistema. En este entorno de desarrollo:

```bash
./zaur macos install
./zaur macos start
./zaur macos status
./zaur macos ollama-check
./zaur macos health
./zaur macos chat --prompt 'Responde brevemente en español.' --metrics-json
./zaur macos logs
./zaur macos restart
./zaur macos stop
```

El ciclo completo se ejecutó en una imagen experimental identificada en `docs/testing-and-ci.md`; los volúmenes de prueba contienen datos sintéticos y deben eliminarse al cerrar una ejecución. El contexto actual es 4096 y el modelo permitido es `qwen3.5:4b`. El modo requiere Ollama nativo local y Docker Desktop. No equivale a una instalación nativa de Linux, aislamiento completo del anfitrión ni producción. No conectes cuentas o datos personales.

El perfil `calculator` y las escrituras sintéticas de memoria son opt-in de operador para pruebas; ambos permanecen desactivados en el perfil normal. La revisión de memoria se hace con `./zaur macos memory pending`, `preview ID`, `approve ID SHA256` o `reject ID`. No uses un perfil de prueba con datos reales.

En Ubuntu/Mint, el instalador nativo configura un usuario de servicio, permisos, Ollama en loopback y systemd. No lo ejecutes sobre este Mac:

```bash
./install.sh --dry-run
./install.sh
zaur native status
```

El confinamiento del servicio debe validarse en una máquina Linux antes de conectar cuentas. El instalador conserva los datos al desinstalar; la purga requiere confirmación adicional.

## Copias, restauración y eliminación

En Docker, las copias se cifran con `age` y se guardan bajo `.zaur/backups/`. El archivo de claves/contraseñas no se incluye en el repositorio.

```bash
./zaur dev backup
./zaur dev restore NOMBRE_DEL_BACKUP.tar.gz.age
./zaur dev down          # conserva volúmenes
./zaur dev purge         # pregunta DELETE ZAUR DATA; borra volúmenes
```

En Linux nativo:

```bash
sudo zaur native backup
sudo zaur native restore /var/lib/zaur/backups/NOMBRE.tar.gz.age
sudo zaur native update
sudo zaur native uninstall
```

La restauración reemplaza estado/configuración/credenciales tras crear antes una copia de seguridad cifrada y pedir confirmación. La opción de purga durante desinstalación requiere una segunda confirmación.

## Arquitectura

- [Arquitectura actual y límites](docs/architecture.md)
- [Evaluación de Hermes y fuentes oficiales](docs/research/hermes.md)
- [Auditoría del árbol Hermes local, dependencias, interfaces y rutas de ejecución](docs/research/hermes-local-audit.md)
- [Mapa funcional y brechas de ZAUR](docs/research/feature-map.md)
- [Proyectos externos candidatos](docs/research/candidate-projects.md)
- [Decisiones de arquitectura](docs/adr/README.md)
- [Riesgos y bloqueos](docs/risk-register.md)
- [Roadmap y aceptación](docs/roadmap.md)
- [Pruebas, CI y resultados de esta sesión](docs/testing-and-ci.md)
- [Auditoría y consolidación de GitHub Actions](docs/research/github-actions-audit.md)
- [Línea base previa a la poda CI de Hermes](docs/research/hermes-vendor-baseline.md)
- [Avisos de terceros](THIRD_PARTY_NOTICES.md)
- [Skills locales y descubrimiento de Codex](docs/skills.md)
- Skills de trabajo: `.agents/skills/` (ubicación de Codex respetada; los archivos trasladados por el usuario se conservan).
- [Identidad visual, paleta y uso de los iconos](assets/brand/README.md)

## Licencia

ZAUR conserva su licencia MIT para el código propio. Hermes está incorporado en `engine/`; su correspondencia de archivos con los objetos Git oficiales se verificó en copia limpia, pero el tag/commit no tienen firma verificable. Los avisos anidados se conservan; licencias de algunos assets/dependencias y el SBOM del artefacto distribuible siguen pendientes. Consulta [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), la [auditoría local](docs/research/hermes-local-audit.md) y el [ADR 0007](docs/adr/0007-vendor-hermes-source.md). ZAUR es independiente y no es un producto oficial de Nous Research.
