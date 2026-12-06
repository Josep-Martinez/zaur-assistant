# Recursos visuales de ZAUR

Esta carpeta reúne los recursos de marca para GitHub, aplicaciones y futura distribución web.

## Estructura

- `palette.css`: fuente de verdad de los colores de marca.
- `app/`: iconos de aplicación en varios tamaños y formato ICO.
- `github/avatar.png`: símbolo cuadrado para el avatar del repositorio y el encabezado del README.
- `github/social-preview.png`: imagen horizontal para la vista previa social del repositorio.
- `web/`: favicons, iconos de instalación y manifiesto web.

Se conservan los tamaños distintos porque los destinos de aplicación y web los requieren. Los nombres de archivo son cortos y descriptivos; no se generan copias adicionales.

## Paleta

Los colores se definen en `palette.css` mediante variables CSS `--zaur-*`. GitHub no aplica CSS personalizado al Markdown del README; el encabezado usa el avatar rasterizado, que ya incorpora los colores de la paleta.

## Encabezado del README

El README utiliza `github/avatar.png` como imagen decorativa junto al título textual `ZAUR`. El título conserva la estructura semántica para lectores de pantalla. `github/social-preview.png` queda disponible para configurar la vista previa social de GitHub.
