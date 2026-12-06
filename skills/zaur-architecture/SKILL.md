---
name: zaur-architecture
description: Diseña o revisa arquitectura modular de ZAUR, reutilizando Hermes y minimizando componentes, permisos y divergencia upstream.
---

# Arquitectura de ZAUR

## Cuándo usarla

Úsala cuando se proponga una capacidad, nuevo componente, dependencia, frontera entre procesos, esquema de datos o cambio que afecte portabilidad, instalación u operación.

## Flujo

1. Define la necesidad de usuario y el resultado observable. Distingue requisito de preferencia técnica.
2. Lee el README, `AGENTS.md`, arquitectura, roadmap, riesgos y ADR relacionados.
3. Comprueba qué ofrece la versión de Hermes fijada antes de proponer código propio. Si el pin no existe todavía, documenta la incertidumbre.
4. Traza actores, flujo de datos, confianza, permisos, fallos y ciclo de vida (instalar, actualizar, backup, restore, desinstalar).
5. Separa lógica común de Linux/AMD64/ARM64 y de integración específica del host, sin abstraer diferencias inexistentes.
6. Evalúa el componente más pequeño que resuelve la brecha. Rechaza capas, servicios o bases de datos redundantes.
7. Declara alternativas y consecuencias. Actualiza un ADR si cambia una decisión duradera.
8. Presenta aceptación comprobable y riesgos residuales antes de una implementación amplia.

## Invariantes

- Hermes permanece upstream y versionado; no crear un segundo loop de agente.
- Ollama local es la única ruta de inferencia.
- Docker es solo dev/test; producción nativa Mint/Ubuntu AMD64.
- Conectores y MCP son adaptadores, no fronteras de seguridad por sí mismos.
- El código determinista decide permisos y validación de acciones.
- Una capacidad no se declara implementada solo porque aparezca en un diseño.

## Resultado esperado

Entrega una propuesta corta con: brecha, reutilización upstream comprobada, diagrama/flujo si aporta claridad, permisos y datos, cambios mínimos, compatibilidad ARM64/AMD64, pruebas de aceptación y ADR/riesgos que deben actualizarse.
