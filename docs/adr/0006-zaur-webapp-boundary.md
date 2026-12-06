# ADR 0006: Aplicación web propia y frontera con Hermes Webapp

- **Estado:** Aceptada; API de Hermes debe validarse en runtime.
- **Fecha:** 2026-12-06.

## Contexto

Hermes Desktop/Webapp ya comparte gateway, sesiones y agente, lo que evita un backend de chat duplicado. Sin embargo, la Webapp actual también ofrece terminal, árbol de archivos de host, Git y exposición del entorno del usuario OS. Una sesión autenticada equivale a controlar muchas capacidades del proceso. ZAUR requiere un panel accesible desde navegador, pero no ese control general.

El dashboard legado está deprecado. La gateway documenta HTTP + SSE, API compatible con OpenAI y WebSocket JSON-RPC `hermes-gateway-v1` en `/api/ws`; conexiones WebSocket utilizan tickets de un solo uso. Estas interfaces deben revisarse contra el pin exacto antes de la implementación.

## Decisión

- No habilitar la Webapp Hermes upstream en la configuración ZAUR ni exponer el dashboard legacy.
- Mantener Hermes como runtime y usar sus sesiones/gateway para la conversación, tras validar autenticación y herramientas efectivas.
- Diseñar una UI web ZAUR propia para identidad, configuración local, estado e integraciones.
- No enviar al navegador credenciales ni concederle API gateway genérica. Un backend complementario solo se añade para aplicar permisos de servidor o guardar configuración ZAUR que no cubra Hermes. Ese backend no duplica el loop de agente.
- Reutilizar componentes presentacionales de Hermes solo tras revisar licencia, dependencias, frontera browser/Node y capacidad expuesta. No copiar las superficies de terminal/filesystem/Git.
- Inicio siempre en loopback. Acceso remoto requiere un canal autenticado y cifrado probado, separado de Ollama.

## Consecuencias

- No hay interfaz web operativa en esta fase; la única operación de chat disponible será CLI si Hermes llega a instalarse.
- La interfaz ZAUR es producto propio, no un skin de capacidades inseguras.
- Antes de implementarla hay que probar el gateway en el pin exacto, obtener lista de APIs/campos, diseñar autorización/CSRF/origin y decidir si la configuración debe pasar por una fachada backend.
- React/TypeScript/Vite pueden usarse si resultan adecuados; no son decisiones cerradas ni hay infraestructura frontend creada.
