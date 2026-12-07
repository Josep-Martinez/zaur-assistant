# ADR 0006: Aplicación web propia y frontera con Hermes Webapp

- **Estado:** Aceptada; decisión permanente de acceso local. La revisión de componentes confirma que no hay una frontera reutilizable de Hermes Webapp con dependencias/licencias seguras; el runtime construido mantiene la UI upstream excluida.
- **Fecha:** 2026-12-06.

## Contexto

Hermes Desktop/Webapp ya comparte gateway, sesiones y agente, lo que evita un backend de chat duplicado. Sin embargo, la Webapp actual también ofrece terminal, árbol de archivos de host, Git y exposición del entorno del usuario OS. Una sesión autenticada equivale a controlar muchas capacidades del proceso. ZAUR requiere un panel accesible desde el navegador local, pero no ese control general ni acceso desde otros dispositivos.

El dashboard legado está deprecado. La gateway documenta HTTP + SSE, API compatible con OpenAI y WebSocket JSON-RPC `hermes-gateway-v1` en `/api/ws`; conexiones WebSocket utilizan tickets de un solo uso. Estas interfaces deben revisarse contra el pin exacto antes de la implementación.

## Decisión

- No habilitar la Webapp Hermes upstream en la configuración ZAUR ni exponer el dashboard legacy.
- Mantener Hermes como runtime y usar sus sesiones/gateway para la conversación, tras validar autenticación y herramientas efectivas.
- Diseñar una UI web ZAUR propia para identidad, configuración local, estado e integraciones.
- No enviar al navegador credenciales ni concederle API gateway genérica. Un backend complementario solo se añade para aplicar permisos de servidor o guardar configuración ZAUR que no cubra Hermes. Ese backend no duplica el loop de agente.
- Reutilizar componentes presentacionales de Hermes solo tras revisar licencia, dependencias, frontera browser/Node y capacidad expuesta. No copiar las superficies de terminal/filesystem/Git.
- ZAUR Web es exclusivamente local. Frontend, backend y servicios internos se enlazan únicamente a loopback o sockets Unix. Nunca se escucha en `0.0.0.0` o interfaces externas ni se publica el panel en Internet o LAN.
- No se admite publicar el panel mediante túnel, proxy inverso externo, Tailscale u otro servicio de acceso remoto. Las conexiones salientes de conectores autorizados son una capacidad distinta y se limitan por destino y operación.
- Ollama solo es accesible en loopback. Los servicios internos se comunican mediante sockets Unix o conexiones loopback según su frontera de proceso.
- ZAUR Web exige autenticación local y autorización aplicada por backend. Debe protegerse contra CSRF, XSS, SSRF, DNS rebinding, Host/Origin no confiables y accesos iniciados por otros procesos o páginas locales.
- Los canales de mensajería autentican y autorizan a sus actores de forma independiente; nunca exponen ni actúan como proxy del panel administrativo.
- Un bind a loopback no aísla frente a otros procesos del mismo host ni sustituye autenticación. La aceptación exige comprobar listeners IPv4/IPv6 en el host, rechazar solicitudes Host/Origin hostiles y demostrar desde un segundo dispositivo que el panel y Ollama no son alcanzables.
- En el entorno Docker de desarrollo, el relay de inferencia escucha solo en loopback y el servicio Hermes comparte su namespace de red privado para llamarlo. Compose no publica puertos. Esta disposición estática aún requiere smoke tests de runtime; no se considera validación de aislamiento.

## Consecuencias

- No hay interfaz web operativa. El smoke runtime confirma que el CLI clásico se deniega bajo `locked-v1`; una interfaz de chat ZAUR requiere su API allowlist y sus autorizaciones de servidor en una fase posterior.
- La interfaz ZAUR es producto propio, no un skin de capacidades inseguras.
- Antes de implementarla hay que probar el gateway en el pin exacto, obtener lista de APIs/campos y diseñar autenticación, autorización, CSRF, Origin, Host, SSRF y DNS rebinding en backend. La prueba de red desde otro dispositivo se debe ejecutar en Linux real.
- React/TypeScript/Vite pueden usarse si resultan adecuados; no son decisiones cerradas ni hay infraestructura frontend creada.
- No se declara segura la web solo por el diseño, YAML, un escáner o una prueba local; se requiere evidencia negativa de ejecución en la fase final de seguridad previa a cuentas/publicación.
