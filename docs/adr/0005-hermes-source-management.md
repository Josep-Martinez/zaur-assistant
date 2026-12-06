# ADR 0005: Gestionar el código fuente de Hermes

- **Estado:** Propuesta condicionada; no aplicada porque falta URL/acceso al espejo y el índice Git local es de solo lectura.
- **Fecha:** 2026-12-06.

## Contexto

ZAUR necesita poder modificar Hermes con historial y conservar upstream para actualizaciones. El repositorio de ZAUR es privado. Crear un fork GitHub de un proyecto público no permite mantenerlo privado; un fork público expondría futuras modificaciones de Hermes específicas de ZAUR. Un submódulo privado necesita una URL, autenticación de solo lectura para instalación/CI y acceso de escritura para el equipo.

## Alternativas

| Alternativa | Ventajas | Costes/riesgos |
| --- | --- | --- |
| Fork público GitHub + submodule | Vínculo de fork y flujo GitHub upstream directo | Hace públicas las diferencias de código de ZAUR; inadecuado para preservar privacidad |
| Espejo privado separado + submodule | Historial separado; pin visible como gitlink; el repo ZAUR puede seguir privado; actualizaciones controlables | Hay que crear repo y credenciales de solo lectura para clone/CI; más de un remoto; no aparece necesariamente como fork formal upstream |
| Git subtree en ZAUR privado | Un solo clone y acceso; source y customizaciones junto a ZAUR; no necesita checkout secundario | Mezcla ciclos de vida e historial; updates/merges subtree afectan repo privado completo y pueden complicar contribuciones separadas |
| Clone de upstream al instalar | Sencillo, no incorpora código de Hermes en Git | Requiere red en cada instalación, no lleva cambios ZAUR ni el código al checkout y no satisface el objetivo de modificación versionada |

## Decisión objetivo

Cuando el usuario cree un repositorio remoto privado y confirme acceso, preferir un repo Hermes espejo/derivado privado, con remoto `upstream` oficial y remoto propio `origin`, enlazado desde ZAUR como `upstream/hermes-agent`. Es la mejor separación para mantener parches/deltas, fijar un commit y revisar importaciones upstream sin convertir ZAUR en un vendored tree gigante.

No añadirlo ahora. No inventar la URL ni usar un fork público. La instalación actual usa el upstream oficial, `v0.23.6` y SHA completo. Esto mantiene una base ejecutable potencial pero no integra modificaciones del fork.

Subtree es la alternativa concreta si el usuario decide que un solo repositorio de instalación y CI tiene prioridad sobre la separación del código. No migrar entre estrategias sin decidirlo y probar el flujo de actualización.

## Procedimiento pendiente

1. Crear en GitHub un repositorio privado vacío, por ejemplo `Josep-Martinez/hermes-agent-zaur`, sin inicializar README/licencia.
2. Desde un equipo con Git y autenticación autorizados, crear el espejo inicial:

   ```bash
   git clone --bare https://github.com/NousResearch/hermes-agent.git hermes-agent.git
   git -C hermes-agent.git push --mirror git@github.com:Josep-Martinez/hermes-agent-zaur.git
   ```

3. En una copia de trabajo ZAUR autorizada, reemplazar el clone durante instalación por:

   ```bash
   git submodule add git@github.com:Josep-Martinez/hermes-agent-zaur.git upstream/hermes-agent
   git -C upstream/hermes-agent remote add upstream https://github.com/NousResearch/hermes-agent.git
   git -C upstream/hermes-agent checkout v0.23.6
   git add .gitmodules upstream/hermes-agent
   ```

4. Confirmar que el gitlink resuelve al SHA `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, conservar `LICENSE` y notices, y adaptar instalador/Docker build a usar el submódulo sin descargar otro checkout.
5. Configurar lectura de solo el submódulo para CI (deploy key read-only o token limitado). No guardar credenciales en el repo.
6. Documentar el proceso de actualización: fetch tag upstream, merge selectivo al branch del mirror, revisión del diff, pruebas, backup y actualización del gitlink en ZAUR. Rollback mueve el gitlink anterior y reinstala su SHA.

Las instrucciones no ejecutan clone, creación de repo ni push en esta fase.
