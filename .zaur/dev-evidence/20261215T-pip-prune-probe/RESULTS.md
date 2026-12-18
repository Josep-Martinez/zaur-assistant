# Prueba de poda de pip del runtime

- Fecha: 2026-12-15 (Europe/Madrid)
- Rama/HEAD de origen: `Fase_1C-Inferencia_local_real` / `4ad5e46aa7a02850c75ed6e32e062e016e1d37af`
- Base: `zaur-hermes:validation-37002153`, `sha256:49cd126cd6917cf2a43294f2756241b384f62df36033b329fd89c27af84addd8`, ARM64.
- Probe: `zaur-hermes:probe-pip-pruned`, `sha256:9aea0aca7a98ad931c58fde30bee74142a4d0b6775721349601994d56bd3c623`, 1,891,813,069 bytes, ARM64.
- Datos: volúmenes vacíos efímeros y configuración predeterminada sintética; no se conectó Ollama.

## Motivo

El SBOM base detectó el wheel `/usr/share/python-wheels/pip-24.0-py3-none-any.whl`, el paquete Ubuntu `python3-venv` y su contenido ensurepip/venv. El runtime usa el Python del sistema para utilidades de ZAUR; Hermes emplea el intérprete preinstalado en el árbol inmutable. La fuente del servicio no importa pip ni crea un entorno virtual en el runtime. Por ello, el Dockerfile mueve `python3-venv` del `runtime-base` al `hermes-builder`.

## Resultados

- Prueba primero en rojo contra el Dockerfile previo: detectó `python3-venv` instalado en el runtime base.
- Tras el cambio, `tests/test_docker_runtime_layout.py`: 22 pasadas, 3 subtests.
- El probe derivado quitó `pip-*.whl`, `setuptools-*.whl`, `/usr/lib/python3.12/ensurepip` y `/usr/lib/python3.12/venv`; comprobación del filesystem: `pip_venv_absent`.
- Ejecutó el entrypoint en modo locked con dos volúmenes vacíos, rootfs read-only, tmpfs, red `none`, capabilities retiradas y usuario 10001. `hermes --help` completó y mostró la CLI.
- Suite raíz tras el cambio: 332 pasadas, 180 subtests; `ruff check tests/test_docker_runtime_layout.py`, `ruff format --check` y `git diff --check` pasaron.
- No se obtuvo un nuevo SBOM/SARIF de Scout: el indexador excedió dos minutos sin terminar; se canceló. No se afirma reducción cuantificada de advisories.
- El build canónico `docker build --platform linux/arm64 --file Dockerfile --tag zaur-hermes:validation-4ad5e46a .` se canceló después de 9 min 25 s en `Installing Python dependencies…`, sin error emitido ni avance observable durante más de un minuto. El probe está derivado manualmente de la imagen anterior, así que no sustituye un build final limpio.

El cambio de Dockerfile queda provisional hasta completar el build canónico y repetir el smoke/SBOM en la imagen exacta.
