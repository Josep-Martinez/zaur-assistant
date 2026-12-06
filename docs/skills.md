# Skills locales de ZAUR

Codex admite skills de repositorio bajo `.agents/skills/<skill>/SKILL.md`, y busca en el directorio actual y sus padres hasta la raíz del repositorio. La ubicación oficial se confirmó en la [documentación de OpenAI sobre skills locales de Codex](https://learn.chatgpt.com/docs/build-skills). El usuario ya trasladó las seis skills; se respetó ese movimiento y no se creó otra copia en `skills/`.

| Skill existente | Cuándo usarla |
| --- | --- |
| `zaur-architecture` | Cambios de estructura, límites de componentes o decisiones de diseño |
| `hermes-integration` | Revisión del runtime, configuración, herramientas o extensiones de Hermes |
| `zaur-security` | Análisis de amenazas, permisos, secretos, fronteras o contenido no confiable |
| `zaur-testing` | Diseño y ejecución de validaciones, fixtures o pruebas de regresión |
| `zaur-performance` | Medición de memoria, CPU, latencia, carga de modelos o rendimiento |
| `zaur-installation` | Instaladores, servicios, actualización, backup, restore y eliminación |

Codex detecta cambios locales; si una skill trasladada no aparece en el selector de la app después de abrir ZAUR, reinicia Codex. No reinstales ni dupliques las skills. El README dentro de `.agents/skills/` aún hace referencia a la ruta anterior y no se editó porque ese directorio llegó como solo lectura en este entorno.

Las skills orientan el procedimiento. Las instrucciones del usuario autorizan el trabajo concreto; las skills no impiden pruebas expresamente solicitadas ni autorizan operaciones remotas, cuentas o instalaciones fuera del alcance indicado.
