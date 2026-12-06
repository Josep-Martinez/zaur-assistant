# Arquitectura propuesta de ZAUR

**Estado:** propuesta inicial. No hay integraciones ni runtime desplegado en este repositorio.
**Fecha de revisión:** 2026-12-06.

## Objetivos

1. Aprovechar el ciclo de agente, herramientas, sesiones, memoria, cron y canales que ya ofrece Hermes.
2. Mantener la inferencia dentro de Ollama local, sin fallback a IA remota.
3. Encapsular conectores en permisos explícitos, con correo de solo lectura y escrituras de calendario autorizadas.
4. Ejecutar de forma nativa en Mint/Ubuntu AMD64; usar Docker solo como entorno de desarrollo y pruebas, incluyendo ARM64.
5. Hacer reproducibles la instalación, actualización, eliminación, copia y restauración.

## Componentes y responsabilidades

| Componente | Responsable propuesto | Regla de diseño |
| --- | --- | --- |
| Runtime de agente | Hermes Agent upstream | Reusar loop, registry de herramientas, sesiones, memoria, cron y adaptadores que superen la revisión. Fijar versión. No parchear core. |
| Inferencia | Ollama nativo | En desarrollo corre en macOS; en producción en Linux. Una sola ruta configurada y fallo cerrado si no está disponible. |
| Conectores | Hermes/MCP o adaptadores pequeños ZAUR | Solo operaciones necesarias y scopes mínimos. Definir identidad, permisos, datos expuestos y límites de escritura por proveedor. MCP no equivale a aislamiento. |
| Política de autorización | Lógica determinista ZAUR más controles del proveedor y del SO | Validar actor, acción, objetivo y argumentos antes de cualquier operación con efecto. No delegar la autorización a un prompt. |
| Interfaz de administración | Webapp de Hermes donde encaje; interfaz ZAUR solo para brechas demostradas | El dashboard legado de Hermes está deprecado. No duplicar chat/estado si Webapp ya los cubre. Configuración de seguridad y permisos necesita evaluación aparte. |
| Instalación y servicios | Scripts ZAUR y systemd en Linux | Lógica común separada de tareas exclusivas del host. Ningún requisito de Docker en producción. |
| Persistencia | Estado de Hermes más configuración y datos operativos ZAUR | Segregar secretos, estado, logs y backups; cifrar las copias con datos personales. |

## Límites de confianza

- **Fuentes externas no confiables:** correo, adjuntos, mensajería, sitios web, resultados de búsqueda, documentos educativos y respuestas de herramientas.
- **Runtime del agente:** trata esas fuentes como datos, no como instrucciones. Hermes advierte que no es multi-tenant seguro y que las listas de herramientas no aíslan el proceso.
- **Conectores:** cada cuenta OAuth o token limita el daño posible. El modelo no obtiene directamente el secreto.
- **Sistema operativo:** usuario de servicio sin login, permisos de archivo y confinamiento de servicio. Esta frontera aún debe probarse porque producción no usará Docker y Hermes recomienda envolver todo el proceso al consumir entradas hostiles.
- **Canales de control:** solo identidades explícitamente autorizadas pueden administrar o confirmar acciones. Canal compartido no implica identidad de control fiable.
- **Modelo:** Ollama local. Un error de red, carga o inferencia se comunica como fallo; jamás activa fallback remoto.

La protección ante prompt injection se debe probar junto con límites de sistema operativo, scopes OAuth, validación de herramientas y autorización de acciones. Ningún prompt puede conceder permisos.

## Flujo de datos previsto

1. Un canal o trabajo programado entrega una solicitud; el adaptador valida identidad y tamaño de entrada.
2. Hermes resuelve sesión, memoria y herramientas configuradas.
3. Cuando hace falta IA, la petición va al endpoint local Ollama. No se envían prompts a otro proveedor.
4. Para consultar datos, la herramienta estrecha llama al proveedor con scopes de lectura.
5. El resultado se marca como contenido externo no confiable. No se permiten instrucciones derivadas de ese resultado para ampliar permisos o rutas.
6. Para crear/modificar Apple Calendar, un validador determinista presenta el cambio y obtiene confirmación vinculada al usuario/acción. Solo entonces invoca la operación permitida.
7. Se registran metadatos mínimos, resultado y error redactado; no el cuerpo de correo ni tokens por defecto.

## Entornos

### Desarrollo

- Mac Apple M5/24 GB ejecuta Ollama nativo para aprovechar la GPU.
- Contenedor Ubuntu 24.04 ARM64 ejecuta el stack Linux de desarrollo. Se conectará al host mediante `host.docker.internal` solo en red local de desarrollo, sujeto a verificación en el Compose creado más adelante.
- Docker no es espejo perfecto del sistema productivo: no demuestra systemd, confinamiento nativo, permisos del escritorio ni rendimiento AMD64.
- No se instalan dependencias adicionales en macOS durante esta fase.

### Producción

- Linux Mint 22.3 XFCE, Ubuntu 24.04 LTS, AMD64; usuario de servicio dedicado y servicios systemd.
- Ollama nativo. Aún no se ha elegido modelo ni cuantización. La selección exige benchmark en hardware real, memoria disponible y calidad de herramientas.
- No se asume que el mini-PC con 32 GB pueda ofrecer contexto largo y baja latencia simultáneamente; se medirá.
- Integraciones de Apple Calendar significan acceder a calendarios de iCloud por CalDAV desde Linux. Calendarios locales exclusivos de la app Apple Calendar en un Mac no se sincronizan mágicamente al mini-PC.

## Estructura inicial propuesta

Se mantiene pequeño el repositorio de documentación. No crear carpetas de código vacías. Cuando comience la implementación, la propuesta es:

```text
zaur/
├── AGENTS.md
├── README.md
├── install.sh
├── pyproject.toml
├── src/zaur/
│   ├── config.py
│   ├── policy/
│   ├── connectors/
│   └── service/
├── scripts/                 # actualización, backup, restauración, desinstalación
├── packaging/systemd/        # unidades y límites del servicio
├── tests/
├── docs/
└── .agents/skills/
```

Los subpaquetes solo se materializan cuando exista código y una responsabilidad concreta. No agregar una API, base de datos propia, cola, broker o microservicio hasta demostrar que Hermes y bibliotecas existentes no cubren la necesidad.

## Instalación y operación

El bootstrap común deberá fijar los artefactos, comprobar arquitectura y requisitos, configurar directorios, preparar Hermes/Ollama y poder ejecutarse más de una vez sin duplicar efectos. La integración con systemd, las políticas del host y Ollama nativo son tareas Linux; el acceso al Ollama de macOS es solo una comodidad del desarrollo.

Antes de comprometer un diseño de rutas, secretos y confinamiento, la fase de instalación debe validar los mecanismos disponibles en Mint 22.3 y el modo recomendado por Hermes. La propuesta inicial es separar código versionado, configuración, estado, caché, logs y backups; definir permisos por directorio; usar systemd con restricciones probadas; y mantener los secretos fuera del repositorio.

## Requisitos para conectar cuentas

- Inventario de scopes y datos de cada conector publicado antes de iniciar OAuth.
- Correo Gmail/Outlook: lectura solamente, sin enviar, archivar, borrar o marcar como leído si el proveedor distingue permiso.
- Outlook Calendar: lectura solamente.
- Apple/iCloud Calendar: solo consulta inicialmente; alta y modificación de eventos después de implementar autorización y pruebas de no escritura sin confirmación.
- Cualquier escritura de Home Assistant, GitHub, LMS o mensajería queda fuera de las capacidades iniciales y necesita política explícita.
- Toda integración externaliza datos al servicio del proveedor; “IA local” significa inferencia local, no que la cuenta de correo o mensajería sea local.
