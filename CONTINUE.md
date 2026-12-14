# ZAUR — punto de continuación

Actualizado: 14 de diciembre de 2026 (UTC).

## Snapshot

- Rama obligatoria: `Fase_1C-Inferencia_local_real`; HEAD `a140eb39`; `origin/Fase_1C-Inferencia_local_real` sigue en `585b157f`; 9 commits locales por delante. No se hizo push, merge ni cambio de rama.
- Fase 1B se mantiene; 1A y 1C siguen abiertas; Fase 2 no se ha iniciado formalmente.
- Última imagen live ARM64: `sha256:45b5715f37b34dab468d5e262b4b26ab5c194c81520a0b9333fddd66f8e812f1`, construida desde `da510b3f`; Docker Desktop/macOS M5 no valida Linux nativo. Datos sintéticos únicamente. Ollama local 0.40.22, cloud-off, loopback; modelo utilizado `qwen3.5:4b` con digest autorizado `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13` y contexto reportado 4096.
- La raíz pasó 323 pruebas y 176 subpruebas; la suite focal memoria/chat/cancelación/config/supervisor pasó 127 y 42. Siete regresiones Hermes incompatibles con fixtures WhatsApp se adaptaron a Telegram sintético/denegación; focal 37/37. Otro subset Hermes adaptado pasó 51.
- La partición Hermes canónica 1/4 pasó tras adaptar los siete archivos de WhatsApp retirado: 13.018 pasaron, cero fallos, 204 omitidas (55 archivos Linux y 15 Windows) en 1.223 archivos/700,9 s. Evidencia `hermes-canonical-slice-1-adapted.txt`. La partición 2/4 fue interrumpida por el cierre de la ejecución al 19,5% (2.661 pasaron, un fallo conocido de expectativa hosted para `zaur_test_add`); no quedó un resultado completo. **Acción inmediata: adaptar y probar la expectativa de regresión; relanzar 2/4 y continuar 3/4–4/4 si recursos/tiempo lo permiten.** No presentarla como suite completa ni CI hosted.
- Procedencia Hermes del índice exacto `c70c96ac3741e0942cc7aee7a03142f1c41d4791`: PASS, 28.203 upstream, 198 exclusiones, 310 deltas (23 adiciones), 44 EOL, 28.226 archivos/275.500.056 bytes, cero diferencias inesperadas. Inventario SHA256 `469710e5307502dc91573268eb06ad95974a313f0c2ec9f4e7114c7b84e249d7`; firma upstream sin verificar. La prueba estaba atada al índice anterior al último commit `a140eb39`, que solo confirmó esos mismos cambios de tests/manifiesto/evidencia.
- Memoria: recuperación SQLite/FTS5 léxica 24/24 in-sample, 12/12 holdout, 4/4 sin resultados; generación de preguntas naturales 6/6 con un recuerdo y 3/3 repetidas, insuficiente para probar el objetivo ≥90 %. Ciclo add/restart/read/patch/delete aprobado live en una imagen anterior, verificado directo en SQLite/FTS5. JSON probado solo en ruta auxiliar de títulos. Tool call `zaur_test_add` devolvió 42 live. Streaming/cancelación RPC en inferencia pasó; nueva recuperación/cancelación idempotente durante `prompt.submit` solo tiene pruebas locales. Ctrl-C del host dejó health colgado hasta reiniciar Compose. Contexto efectivo por solicitud no se midió.
- Open Instinct se revisó temporalmente en commit `2e5e71b72622d1262e212da7deb0e785bd95facd`, licencia MIT; no se copió código ni se añadieron dependencias. ZAUR implementa prefetch léxico propio. Diario, perfil, instrucciones permanentes, listas/tareas y scheduler siguen como criterios pendientes; scheduler/automatizaciones en Fase 6.
- Bloqueos 1A: vulnerabilidades/licencias/NOASSERTION y SBOM exacto de publicación abiertos; `css-what@6.2.2` en lock del website; minimatch permanece bajo mínimo de edad y advisories posteriores. CI hosted run `49171317444` sobre remoto `585b157f`: deps/licencias FAIL, Linux AMD64 cancelado tras ~50 min, otros jobs listados como PASS. No se hizo push.
- Docker Compose temporal de ZAUR y Ollama están activos para esta sesión. El volumen `zaur-macos-isolated_hermes_data` y volúmenes `zaur_zaur_*` tienen procedencia incierta: preservarlos. Cerrar solo el proyecto/volumen sintético identificado al final y descargar modelo de RAM sin borrarlo del disco.

## Cambios locales pendientes de commit

Los documentos de arquitectura, ADR, Open Instinct, riesgos, roadmap, pruebas/CI y este checkpoint están modificados. Revisarlos juntos; confirmar que no contienen datos personales; `git diff --check` y escaneo de secretos; commit pequeño Conventional Commits en inglés.

## Cola priorizada

1. Diagnosticar y corregir la expectativa de `zaur_test_add` en `test_sandbox_scope_conformance`; probarla focalmente y volver a ejecutar partición canónica 2/4; luego intentar 3/4 y 4/4.
2. Ejecutar regresiones necesarias sobre la revisión final, lint/format y suite raíz si cambia código. No confundir subsets con suite canónica completa.
3. Medir/revalidar ciclo de memoria en la imagen exacta final; ampliar recall con evaluación holdout independiente si el runner lo permite, sin ajustar con el holdout.
4. Completar pruebas live de JSON Schema, cancelación/desconexión/backpressure, tool call, fallos de Ollama/SQLite y recuperación; documentar límites de `num_ctx`.
5. Continuar P1 de 1A: versiones y findings oficiales de minimatch/css-what, dependencias runtime, licencias, inventarios, OSV/Scout. No desactivar cuarentenas ni escáneres.
6. Volver a ejecutar las particiones Hermes 2/4–4/4 si recursos/tiempo lo permiten; no habilitar WhatsApp para satisfacer tests.
7. Actualizar roadmap, arquitectura, riesgos, evidencia y procedencia por snapshot; commits locales pequeños. No hacer push ni merge.
8. Cerrar el entorno según las instrucciones del usuario: cancelar inferencias, `ollama stop qwen3.5:4b`, parar ZAUR Compose, detener Ollama y cerrar Docker Desktop solo si no sirve a otros proyectos; preservar modelos/imágenes/volúmenes inciertos; dos comprobaciones de procesos/listeners; remover clone temporal Open Instinct y snapshot Hermes temporales exactos.

El usuario autorizó skills ECC compatibles y subagentes para este alcance. No conectar cuentas reales, usar información personal, habilitar canales o iniciar formalmente Fase 2.
