# Pruebas, CI y convenciones

**Estado:** convenciones propuestas; el repositorio todavía no tiene código ni suite de pruebas.

## Pirámide de comprobación

| Capa | Qué verifica | Datos y entorno |
| --- | --- | --- |
| Unidad | Validación de configuración, permisos, scopes declarados, autorización de acción, límites de rutas, sanitización/redacción, fechas y recurrencias | Fixtures sintéticas y reloj inyectable |
| Contrato de conector | Operaciones expuestas, argumentos, errores, ausencia de métodos de escritura prohibidos | Servidores falsos y respuestas construidas; sin cuentas personales |
| Integración local | Hermes/Ollama, MCP/adaptadores, SQLite, mensajes y archivos de prueba | Red local de CI, contenedores solo para dev/test |
| Seguridad | Prompt injection, identidad no autorizada, argumentos manipulados, path traversal, SSRF, fugas en logs, desactivación de toolsets, bloqueo de salida a proveedor cloud | Corpus sintético versionado sin datos personales |
| Instalación/operación | Idempotencia, systemd, usuario de servicio, permisos, actualización, rollback, backup/restore | VM/imagen limpia Linux Mint 22.3 AMD64; Ubuntu ARM64 y AMD64 para lógica compartida |
| Rendimiento | Arranque, RAM, tokens/s, latencia, cola, presión de memoria y concurrencia | Modelo/quant exacto y hardware registrado; separar cold start/warm |

## CI propuesto

1. Validación de Markdown y enlaces internos.
2. Escaneo de secretos y archivos no permitidos (configuración, tokens, backups, logs privados).
3. Estilo, análisis estático, tipado y pruebas unitarias en la versión Python fijada por el proyecto.
4. Pruebas de contrato e integración sin servicios personales, APIs de pago o modelo descargado por CI.
5. Matriz Ubuntu 24.04 AMD64 y ARM64 para componentes compartidos. Mint AMD64 como prueba de release en VM, no como sustituto de la matriz ligera.
6. Auditoría de dependencias, licencias y advisories; generar SBOM al empaquetar.
7. Fijar acciones de GitHub Actions a SHA completo y revisar cambios de workflow como código privilegiado.
8. No hacer despliegue, push de tags ni publicación automática de artefactos en esta fase.

Las herramientas exactas de lint, tipado, validación Markdown y escaneo se elegirán al crear el primer paquete de código. No añadir hoy dependencias que el proyecto aún no utiliza.

## Convenciones de código

- Python: tipos explícitos, módulos de responsabilidad única, sin `Any` salvo excepción razonada; validación en cada frontera de confianza.
- Nombres de interfaces y configuración deben coincidir con documentación real de la versión Hermes fijada.
- No se permite ejecutar texto del modelo como código, shell o plantilla evaluable.
- Errores distinguen autenticación, permisos, red, límites de tasa, contenido inválido y fallo local del modelo sin incluir secretos.
- Fechas internas con zona explícita; convertir a zona de usuario en presentación.
- Dependencias fijadas y revisadas; añadir una biblioteca requiere justificar por qué el runtime o stdlib no basta.

## Convenciones de pruebas

- Pruebas deterministas y reproducibles; no dependen de Internet ni de hora real.
- El camino normal usa fake providers y datos sintéticos.
- Pruebas live contra cuentas reales se mantienen separadas, opt-in manual, sin CI y nunca se ejecutan sin autorización explícita.
- Cada operación con efecto tiene casos para: no autorizado, actor equivocado, destino cambiado, argumento inválido, repetición/reintento, cancelación y fallo parcial.
- Cada capability nueva prueba también que las capacidades vecinas prohibidas siguen denegadas.
- No descargar modelos en CI. Benchmark en hardware designado y documentar artefactos ya presentes.

## Git y cambios

- Ramas: `<tipo>/<alcance>-<resumen>`; por ejemplo `docs/hermes-audit` o `feat/gmail-readonly`.
- Commits Conventional Commits: `docs:`, `feat:`, `fix:`, `test:`, `build:`, `security:`.
- PR acotado: objetivo, decisiones, permisos/datos afectados, pruebas, limitaciones, pasos de rollback y cambios de terceros/licencia.
- Main protegida con CI obligatorio, revisión, conversaciones resueltas y sin force-push/bypass; configurar cuando se autorice GitHub.
- Nada de push/release/PR externo sin instrucción explícita del usuario.
