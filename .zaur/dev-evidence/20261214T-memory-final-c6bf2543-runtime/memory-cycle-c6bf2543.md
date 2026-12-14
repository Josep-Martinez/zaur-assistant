# Ciclo live de memoria sobre la imagen c6bf2543

- Fecha: 14 de diciembre de 2026
- Rama: `Fase_1C-Inferencia_local_real`
- Fuente de imagen: `c6bf254353e5394c797f81e17d3943a3c17cc53e`
- Imagen: ARM64 `sha256:002bc5c477953f413ae5699919f238cf54b334217c25b342d94d17afbe4c0670`
- Modelo: Ollama local `qwen3.5:4b`, digest autorizado `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, contexto 4096
- Runtime: proyecto efímero `zaur-macos-isolated-memory-final-c6bf2543`; volumen nuevo y sintético; perfil de operador `sqlite-approved`; sin cuentas ni datos reales.
- Harness: `runtime-control.py` adapta solo el nombre del proyecto del helper aislado para asignar volumen/state-dir nuevos; la política de runtime y la imagen se mantuvieron sin cambios.

## Resultados

1. La petición natural de recordar la preferencia ficticia de asiento junto a la ventana generó una propuesta `add` en `user`. El operador revisó contenido y digest exactos y aprobó. Qwen contestó en inglés pese a la petición en español.
2. Se reinició ZAUR sobre el mismo volumen. En una sesión nueva, «¿Qué asiento debería elegir en mi próximo viaje?» respondió la preferencia de ventana correctamente. La salida tardó 4,02 s (primera salida 3,39 s; 2.447 tokens de entrada y 14 de salida reportados).
3. La corrección natural a preferencia de pasillo produjo un alta en `profile`, no un `patch` del registro `user`; se rechazó. La fila `user` de ventana seguía activa y el journal de mutaciones estaba vacío.
4. El primer intento natural de olvido tuvo error transitorio del turno, sin propuesta pendiente; health siguió respondiendo. El segundo generó dos propuestas idénticas `remove` para el registro exacto. Se aprobó una con su digest. Una segunda aprobación de la propuesta duplicada fue rechazada al no existir ya el objetivo; se rechazó el sobrante y el estado terminó con 0 aprobaciones pendientes.
5. Lectura SQLite después del borrado: 0 filas activas coincidentes, 0 filas FTS5 coincidentes, 0 filas del journal. La pregunta nueva «¿Qué tipo de asiento suelo preferir cuando viajo?» produjo preferencias inventadas de vuelos/compañías/fila, sin recuerdo en el store.

## Evaluación

- Persistencia, recuperación natural de la paráfrasis probada, aprobación digest-bound, rechazo de la actualización mal encaminada, borrado aprobado y limpieza FTS/journal pasaron en esta imagen.
- La generación tras olvido falló por alucinación; la actualización natural falló por clasificación/enrutamiento y el borrado tuvo una respuesta transitoria seguida de duplicación de propuestas. No se alcanza el objetivo de recall natural del 90 %.
- Esta muestra es un escenario sintético dirigido, no el benchmark representativo ni su holdout. La recuperación determinista previa halló el dato; Qwen utilizó ese contexto esta vez y no lo hizo de forma fiable tras borrarlo.
- El runtime empleó 4096 tokens configurados; `prompt_eval_count` es el contador real reportado por Ollama para el turno, no una medición independiente de `num_ctx` efectivo.

Las respuestas completas no se conservan; este resumen solo incluye resultados sintéticos. `runtime-control.py` y el state-dir identificado sirven para reproducir y limpiar el proyecto de prueba; su volumen es exclusivamente sintético.
