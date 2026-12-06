---
name: zaur-testing
description: Diseña pruebas reproducibles para ZAUR, en especial permisos negativos, contratos de conectores, seguridad e instalación multiplataforma.
---

# Pruebas de ZAUR

## Cuándo usarla

Úsala al diseñar aceptación, añadir capacidades, tocar autorización, corregir incidentes, revisar compatibilidad o preparar releases.

## Flujo

1. Define comportamiento esperado, entrada válida/inválida, actor, permisos y estados de fallo.
2. Elige la capa más pequeña que lo demuestra: unidad, contrato, integración local, seguridad, instalación o rendimiento.
3. Usa clock injection, fake providers, fixtures sintéticas y modelos ya instalados; no accedas a cuentas personales ni servicios externos en CI.
4. Para acciones con efecto, cubre denegación, identidad incorrecta, destino alterado, duplicado/retry, cancelación, timeout y fallo parcial.
5. Prueba que datos hostiles no amplíen toolsets, rutas, scopes, red o destinatarios.
6. Prueba logs y excepciones en busca de tokens, mensajes o contenido privado.
7. Ejecuta las pruebas solo si la instrucción vigente del usuario lo autoriza; no instales dependencias para probar sin permiso.
8. Informa comandos y resultados exactos; separa “no ejecutado” de “falló”.

## Requisitos para ZAUR

- Matriz ARM64 y AMD64 para componentes compartidos; VM Linux Mint AMD64 para systemd/instalador productivo.
- Pruebas de que el correo y Outlook Calendar no tienen ruta de escritura.
- Prueba de que Apple Calendar no escribe sin confirmación ligada a la acción actual.
- Prueba de que un Ollama caído no activa inferencia remota.
- Pruebas de inyección, path traversal, symlink, SSRF, usuario de canal no permitido y fuga de secretos.
- Pruebas con servidores falsos, no tokens reales. Integración live, si se autoriza, separada de CI y opt-in.

## Resultado esperado

Tabla de aceptación con escenario, resultado esperado, capa, fixture y comando. No afirme que se ejecutó hasta recibir el resultado real del runner.
