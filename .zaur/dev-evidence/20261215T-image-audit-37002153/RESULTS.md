# Auditoría de locks e imagen de runtime

- Fecha: 2026-12-15 (Europe/Madrid)
- Rama: `Fase_1C-Inferencia_local_real`
- Código del artefacto: `37002153` (HEAD documental actual: `6e572647d5733a394600de7f64b1db142e0a3642`)
- Modelo/runtime: imagen ZAUR experimental ARM64; no se inició ZAUR durante esta auditoría.
- Datos: inventarios de dependencias y resultados de escáneres; sin datos personales.

## Imagen ARM64 exacta

- Referencia: `zaur-hermes:validation-37002153`
- Digest: `sha256:49cd126cd6917cf2a43294f2756241b384f62df36033b329fd89c27af84addd8`
- Plataforma/tamaño: `linux/arm64`, 1,891,787,268 bytes.
- Docker Scout: `v1.28.0 (darwin/arm64)`.
- SBOM SPDX: 328 paquetes; el índice Scout contó 288 paquetes; 66 declaraciones `NOASSERTION`.
- SARIF: 75 findings/IDs, 18 PURLs vulnerables: 1 alta, 66 medias, 8 bajas.
- No se encontró `pkg:npm/minimatch` en el SBOM de la imagen.
- El scanner detecta presencia y advisories; no establece alcanzabilidad ni explotabilidad.

Archivos y SHA-256:

| Archivo | SHA-256 |
| --- | --- |
| `runtime.spdx.json` | `3604f6251747ddade43c54dbe99ae1406f48eb8ed6ca5205cad71d968a99d2af` |
| `runtime.sarif.json` | `cced6a79eb6348c1acce381bc4a2eb5566113c7d632d37b841ce6dd02240bb71` |

## Locks fuente

- OSV-Scanner oficial `2.7.1`, binario Darwin ARM64 SHA-256 `b22c02877a811c8f78956e8643efa554932b7378f590d13f8e97d4e9448a29f3`.
- Escaneo: `engine/uv.lock`, `engine/pm/uv.lock`, `engine/pnpm-lock.yaml` y `engine/optional-skills/finance/dcf-model/requirements.txt`.
- 338 paquetes Python root, 4 PM, 935 PNPM y 4 requisitos DCF; SBOM fuente combinado: 1,285 entradas.
- 21 ocurrencias se deduplican en 11 pares advisory/PURL: diez del sentinel editable `hermes-agent@0.0.0` ya revisados individualmente para el pin local en `docs/research/hermes-placeholder-advisory-review.md`, y GHSA-3924/CVE-2026-141514 de `minimatch@11.0.9`.
- `minimatch` no aparece en la imagen runtime. La cuarentena PNPM vence el 22 dic 2026 a las 18:07:54 UTC; se conserva el lock sin eludirla.
- Exit code OSV: 1 por hallazgos. El resultado no implica que todos los paquetes estén instalados ni que el código vulnerable sea alcanzable.

Archivos y SHA-256:

| Archivo | SHA-256 |
| --- | --- |
| `source-locks.osv.json` | `1b547fc90c3bb081cb2439fcf92ceb0ec9e8e9b46f974394042a4b4b4de87fb7` |
| `source-locks.spdx.json` | `fc4f7c85ad0055e68fe70e1b78810d39fb2c552cedbc031a7561a1d7d4a1c20c` |

## Matrices y límites

- `runtime-vulnerability-triage.csv`: matriz SARIF derivada; findings detectados quedan abiertos hasta revisar el paquete, origen, advisory y mitigación.
- `runtime-license-inventory.csv`: inventario extraído del SBOM, no autorización de redistribución.
- `source-locks-vulnerability-triage.csv`: matriz OSV deduplicada; los findings del placeholder conservan sus condiciones de runtime pendientes.
- `derive_runtime_audit.py` y `derive_lock_triage.py`: transformaciones reproducibles de los JSON a matrices; no alteran fuente ni locks. Los JSON/CSV de OSV y SPDX se sanitizaron sustituyendo el prefijo absoluto del checkout por rutas relativas; el contenido de advisories y paquetes permanece intacto y los hashes son de la copia sanitizada.
- El SBOM runtime representa únicamente esa imagen ARM64 experimental, no el runtime instalado nativo ni una distribución final. No se generó AMD64 en este bloque.

## Comandos principales

```text
docker scout sbom local://zaur-hermes:validation-37002153 --platform linux/arm64 --format spdx --output runtime.spdx.json
docker scout cves local://zaur-hermes:validation-37002153 --platform linux/arm64 --format sarif --output runtime.sarif.json
osv-scanner scan source -L engine/uv.lock -L engine/pm/uv.lock -L engine/pnpm-lock.yaml -L engine/optional-skills/finance/dcf-model/requirements.txt --all-packages --all-vulns --format json --output-file source-locks.osv.json
osv-scanner scan source -L engine/uv.lock -L engine/pm/uv.lock -L engine/pnpm-lock.yaml -L engine/optional-skills/finance/dcf-model/requirements.txt --all-packages --all-vulns --format spdx-2-3 --output-file source-locks.spdx.json
```
