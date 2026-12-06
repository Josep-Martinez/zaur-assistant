---
name: hermes-integration
description: Verifica capacidades y configuración de la versión fijada de Hermes antes de adaptar ZAUR o crear una integración propia.
---

# Integración con Hermes Agent

## Cuándo usarla

Úsala para actualizar Hermes, cambiar proveedor, gateway, herramienta, MCP, plugin, skill, memoria, cron, dashboard o instalador.

## Flujo

1. Encuentra el pin de Hermes en el repo. Si falta, primero propone un pin y un proceso de verificación; no uses `main` como comportamiento implícito de producción.
2. Lee docs oficiales correspondientes a la release y confirma en código fuente qué clave, CLI, interfaz, default y orden de precedencia se implementan.
3. Busca tests upstream o fixtures que prueben el comportamiento. Registra diferencias entre docs y código.
4. Revisa release notes, advisories, dependencias, defaults de instalación y cambios de migración.
5. Comprueba el toolset efectivo del CLI, Gateway y cron: presets pueden habilitar muchas herramientas. Retira lo innecesario y verifica en ejecución.
6. Confirma la ruta de inferencia y endpoint local Ollama. Simula indisponibilidad y busca todos los caminos de fallback.
7. Comprueba las implicaciones de seguridad de MCP/plugins/hooks/skills y si corren con privilegios del proceso.
8. Prefiere configuración upstream y adaptadores externos. No parchees core ni copies comandos de docs sin revisar el efecto.
9. Añade integración solo después de acordar permisos, pruebas y recuperación de datos.

## Invariantes

- No inventes nombres de configuración o interfaces basándote en otra versión.
- No consideres los filtros de herramientas una sandbox del proceso.
- No instales plugins ni servidores MCP automáticamente desde el agente.
- No uses el dashboard legado deprecado si hay una interfaz actual que cubre el mismo objetivo; comprueba el alcance real de Webapp antes de construir UI.
- Cron de ZAUR no debe ejecutar scripts arbitrarios generados por el modelo.
- Mantén evidencias y URLs oficiales en `docs/research/hermes.md`.

## Resultado esperado

Incluye versión/commit, capacidades nativas aprovechables, configuración verificada, cambios mínimos, pruebas de contrato/seguridad y toda brecha restante. Cita archivo/ruta del código fuente y página oficial; etiqueta inferencias.
