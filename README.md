# ZAUR

Asistente personal autónomo, privado y modular, diseñado para ejecutar la inferencia de IA en el equipo del usuario y apoyarse en Hermes Agent cuando sus capacidades encajen.

## Estado

El repositorio está en fase de arquitectura y documentación. Esta entrega no instala Hermes, no conecta cuentas, no descarga modelos y no contiene todavía integraciones ni un instalador funcional. El único código previo a esta fase era el README inicial; se conserva la licencia MIT existente.

El objetivo de instalación futura es:

```bash
git clone URL_DEL_REPOSITORIO
cd zaur
./install.sh
```

Ese comando es un criterio de aceptación futuro, no una instrucción ejecutable en el estado actual.

## Entornos objetivo

| Uso | Plataforma | Inferencia |
| --- | --- | --- |
| Desarrollo | macOS Apple M5, 24 GB RAM; contenedor Ubuntu 24.04 ARM64 para dependencias Linux | Ollama nativo en macOS, accesible desde el contenedor solo por la red de desarrollo |
| Producción | Linux Mint 22.3 XFCE, Ubuntu 24.04 LTS, AMD64; mini-PC Ryzen, 32 GB RAM y NVMe | Ollama nativo en Linux |

Docker queda limitado a desarrollo y pruebas. Producción debe usar servicios nativos de Linux. ZAUR no debe ofrecer modelos en la nube como ruta principal o alternativa automática.

## Reglas esenciales

- Reutilizar Hermes antes de crear un motor, canal, memoria, cron o sistema de herramientas propio.
- Verificar cada opción de configuración contra la versión exacta de Hermes fijada; no inferir nombres de claves a partir de ejemplos de otra versión.
- Mantener fuera del modelo las credenciales y aplicar permisos mínimos en cada proveedor.
- No habilitar shell arbitrario, ejecución de código, escritura de correo, instalación autónoma de extensiones ni acceso general al sistema de archivos.
- Tratar correo, páginas web, adjuntos, mensajes y resultados de herramientas como contenido no confiable.
- No considerar los filtros del prompt ni las listas de herramientas una frontera de seguridad del sistema operativo.
- No publicar servicios en Internet por defecto. No guardar secretos, tokens, datos personales o copias de seguridad en Git.

## Documentación

- [Reglas para agentes y contribuidores](AGENTS.md)
- [Arquitectura propuesta](docs/architecture.md)
- [Investigación de Hermes](docs/research/hermes.md)
- [Proyectos externos evaluados](docs/research/candidate-projects.md)
- [Roadmap y aceptación por fases](docs/roadmap.md)
- [Pruebas, CI y Git](docs/testing-and-ci.md)
- [Registro de riesgos](docs/risk-register.md)
- [Decisiones de arquitectura](docs/adr/README.md)
- [Skills reutilizables](skills/README.md)

## Primer paso de instalación

Todavía no ejecutes `./install.sh`: no se ha creado. La siguiente fase propuesta es una prueba aislada de seguridad y reproducibilidad del runtime de Hermes en Ubuntu ARM64 y AMD64. No requiere conectar cuentas personales ni descargar modelos.
