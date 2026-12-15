# Recuperación natural explícita y datos aprobados

- Fecha: 2026-12-15 (Europe/Madrid)
- Rama: `Fase_1C-Inferencia_local_real`
- Base HEAD: `1858948c43099ad462033d817cbf3df4824a95ca`; cambios de código posteriores pendientes de commit.
- Datos: fixtures sintéticas en SQLite temporal de pytest; ninguna información personal.
- Ollama: no se utilizó en esta comprobación. La ruta determinista evita generación cuando reconoce una pregunta explícita de memoria.

## Cambio

El provider de memoria ZAUR responde preguntas explícitas como «¿Qué recuerdas sobre el Proyecto Albor?» y «¿Qué sabes de mí?» a partir de SQLite local. Los temas usan consulta léxica FTS5; esto no es búsqueda semántica. Solo se pueden devolver recuerdos con procedencia `hermes-approved-add` o `hermes-approved-patch`, limitados al scope autenticado y al tipo de consulta. La respuesta enumera los textos originales sin decidir cuál prevalece si hay varios. Consultas sin coincidencia, sin almacén o con datos no aprobados abstienen. El prefetch y el dispatcher de herramientas no se ampliaron; no se alteraron permisos ni el proceso de aprobación.

## Validación

- 5 variantes de pregunta sobre un proyecto sintético, en español e inglés, recuperaron el único hecho aprobado pertinente.
- Pregunta por un proyecto inexistente: abstención sin invención.
- Página/documento no aprobado con palabras coincidentes: contenido excluido por el filtro SQL de procedencia.
- Otro scope con un hecho de igual tema: no se filtró al perfil consultante.
- Tras eliminar el hecho aprobado, la misma pregunta abstuvo; SQLite consulta solo filas activas.
- «¿Qué sabes de mí?» y «What do you know about me?» enumeraron únicamente perfil aprobado.
- Respuesta sintética acotada a 3.200 caracteres; los hechos individuales de más de 900 caracteres no se muestran.
- Pruebas focales: `engine/.venv/bin/python -m pytest -q engine/tests/plugins/memory/test_zaur_sqlite_provider.py engine/tests/agent/test_zaur_memory_store.py engine/tests/agent/test_zaur_memory_resolver.py engine/tests/agent/test_zaur_memory_provider_init.py engine/tests/agent/test_memory_manager_fork_scope.py` — **52 passed**.
- Aprobación/session review afectada: `engine/.venv/bin/python -m pytest -q -rs engine/tests/plugins/memory/test_zaur_sqlite_provider.py engine/tests/gateway/test_session_memory_review.py engine/tests/tools/test_write_approval.py` — **83 passed, 1 skipped** (skip explícito porque el caso requiere Linux y este host es Darwin).
- Suite raíz `engine/.venv/bin/python -m pytest -q tests`: **332 passed, 180 subtests**.
- `uv run --locked ty check` sobre provider, store y approval bridge: passed; Ruff check/formato: passed.
- Procedencia Hermes tras actualizar el manifiesto: `PASS`; 27.426 archivos upstream, 975 exclusiones, 301 deltas verificados (26 adiciones), 44 normalizaciones EOL, cero diferencias inesperadas, 246.388.476 bytes. Resultado JSON en `provenance-verification.json`.

## Límites

- No se ejecutó una conversación Ollama→Hermes con el código nuevo ni se reconstruyó la imagen final; esta revisión prueba el provider y el resolver deterministas en tests locales.
- La evaluación no establece la meta end-to-end representativa de exactitud ≥90% ni la variabilidad de generación.
- El recall de temas es léxico y necesita palabras/alias compartidos. Las preguntas abiertas que no se reconozcan continúan por el camino normal de contexto y modelo.
- No se importó código, recurso ni dependencia de Open Instinct; su diseño de memoria/persona sirvió de referencia. SQLite/FTS5, Hermes y las aprobaciones actuales se conservan.
