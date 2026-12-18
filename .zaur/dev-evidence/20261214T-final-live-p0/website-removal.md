# Retirada del website promocional de Hermes — 14 dic 2026

- Rama: `Fase_1C-Inferencia_local_real`
- Hermes: `v0.23.6`, commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141`
- El sitio Docusaurus contenía 777 archivos rastreados (29.2 MB); el tamaño local de 564 MB incluía `node_modules`, `.docusaurus` y `build`, que eran artefactos generados.
- `engine/website` no era Hermes Webapp (`engine/web`) ni estaba en el runtime/staging de ZAUR. Se conservó `engine/web`.
- El lock del sitio contenía `css-what@6.2.2`, afectado por GHSA-2xp8-p559-r942, GHSA-4x64-245j-54h4 y GHSA-9j36-46c5-8qff; la versión 8.1.0 es la corregida. Se retiraron el sitio y sus dependencias/lock/SBOM activos sin cambiar ni eludir release-age.
- Cuatro imágenes editoriales del catálogo del Desktop se importaban desde el sitio; no se encontró concesión de redistribución/marca. Se retiraron también y se mantuvo el catálogo de texto sin arte opcional.
- Cambios verificados: exclusión declarada `website/**`; dos deltas Hermes documentan la retirada del artwork; eliminación de website-specific ignore/secret-scan exemptions.
- Verificación de procedencia del snapshot Git index `f0d49d40de728f5367dfcf142a2c257d8b2ea794`: PASS; 27,426 archivos upstream verificados, 975 exclusiones intencionales, 295 deltas (23 adiciones), 44 EOL normalizados, 27,449 archivos / 246,343,300 bytes; cero diferencias inesperadas. Inventario SHA-256 `1eca4b60c6f0bc768e161195a56d7ddd16319fb5c339e9e2a82cbb63663b2f2c`. La firma upstream no está verificada.
- Pruebas posteriores a la adaptación: `./engine/.venv/bin/python -m pytest -q tests/test_docker_runtime_layout.py tests/test_hermes_provenance_inventory.py` → 30 passed, 12 subtests passed. `python3 scripts/check_secrets.py` → passed; JSON del manifiesto válido; `git diff --cached --check` → passed.
- No se ejecutó el build/typecheck del workspace frontend; su toolchain de desarrollo no incluye Vitest/Prettier ni dependencias completas. El uso del Desktop está fuera de ZAUR runtime; esta limitación queda abierta para cualquier reutilización futura.
