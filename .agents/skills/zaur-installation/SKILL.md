---
name: zaur-installation
description: Diseña instalación, actualización, rollback, backup y restauración idempotentes para ZAUR nativo en Linux y desarrollo separado en Docker.
---

# Instalación y operación de ZAUR

## Cuándo usarla

Úsala al crear o cambiar `install.sh`, servicios, dependencias externas, rutas de datos, actualización, rollback, backup, restore, desinstalación o entorno de desarrollo.

## Flujo

1. Lee restricciones de `AGENTS.md`, arquitectura, ADR de producción nativa y riesgos.
2. Detecta distro, versión, arquitectura, privilegios, conectividad, espacio, RAM y archivos/servicios previos antes de mutar el host.
3. Fija Hermes, Python, paquetes, herramientas y artefactos; verifica origen y hash. No instala `latest` en producción ni ejecuta script remoto no revisado.
4. Previsualiza cambios y solicita autorización para acciones privilegiadas o irreversibles según instrucciones vigentes.
5. Separa lógica común de preparación de la integración del host (systemd, Ollama nativo, permisos y acceso de desarrollo al host).
6. Haz cada operación reentrante: detectar estado, converger a configuración deseada y evitar duplicar usuarios, repos, claves, servicios o entradas.
7. Crea usuario de servicio no-login, permisos mínimos, rutas y red; prueba el confinamiento real antes de conectar cuentas.
8. Actualiza con backup previo, migración reversible y rollback. Si no puede volver atrás, no ocultes el riesgo.
9. Backup incluye inventario claro de secretos/datos, cifrado, permisos y retención; restore valida integridad y permisos sin sobrescribir datos accidentalmente.
10. Desinstalación conserva datos por defecto y separa desinstalar software de borrar datos.
11. Prueba desde VM limpia, segundo run, upgrade, rollback, restore, reboot y uninstall. Ejecuta estas pruebas solo con autorización.

## Invariantes

- El instalador final debe poder ejecutarse mediante `git clone`, `cd zaur`, `./install.sh`, pero no se anuncia hasta verificar criterios de aceptación.
- No Docker en producción; Docker solo desarrollo/test.
- No instalar dependencias en macOS por defecto; Ollama macOS es servicio del host para dev.
- No guardar secretos, tokens, backups o datos privados en Git.
- No abrir puertos públicos ni habilitar SSH remoto como efecto oculto del instalador.
- No conectar cuentas o descargar modelos como paso implícito.

## Resultado esperado

Especificación de sistema previo/posterior, efectos, permisos, ruta y propietario de datos, artefactos fijados, idempotencia, backup/rollback y matriz de instalaciones verificadas. Deja bloqueado el despliegue si falta hash, consentimiento, confinamiento o recuperación.
