# ADR 0003: Producción nativa Linux

- **Estado:** Aceptada; mecanismo de aislamiento pendiente de prueba.
- **Fecha:** 2026-12-06.

## Contexto

Producción se instalará en Linux Mint 22.3 XFCE/Ubuntu 24.04 LTS AMD64. Docker se reserva a desarrollo y pruebas. Hermes recomienda aislamiento del proceso completo al manejar correo/web no confiable.

## Decisión

La instalación final debe ejecutar Hermes, Ollama y ZAUR como componentes nativos de Linux, con servicios systemd. Los scripts comunes se reutilizarán cuando sea viable, separando las acciones específicas del host.

## Prueba pendiente

Antes de conectar cuentas, demostrar que los mecanismos de usuario de servicio, permisos de archivos, systemd y controles de red ofrecen un límite suficiente en ausencia de Docker. Documentar mecanismos y pruebas. Si no es posible, no conectar datos y traer una propuesta revisada al usuario.

## Consecuencias

- Docker Compose no valida systemd ni confinamiento productivo.
- Hay que probar instalación limpia, arranque sin GUI, reinicio, permisos y rollback en VM Mint.
- El endpoint de Ollama no se debe exponer a redes no confiables.
