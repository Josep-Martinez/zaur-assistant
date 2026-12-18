# Revalidación live del runtime reconstruido

- Fecha: 2026-12-14 (UTC)
- Rama: `Fase_1C-Inferencia_local_real`
- Commit fuente: `c6bf254353e5394c797f81e17d3943a3c17cc53e`
- Tree: `051a18ae38a2e4b48c011c83a49c711cbc812927`
- Imagen: `zaur-hermes:dev`, `sha256:002bc5c477953f413ae5699919f238cf54b334217c25b342d94d17afbe4c0670`
- Plataforma/tamaño: Linux ARM64 en Docker Desktop/macOS M5; 1.968.513.164 bytes
- Ollama: local 0.40.22; `qwen3.5:4b`, digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`; `OLLAMA_NO_CLOUD=1`; sin fallback; contexto observado 4096
- Runtime: UID 10001, rootfs RO, `network=none`, `cap_drop=ALL`, PID 128, RAM 4 GiB, CPU 2; cero puertos publicados

## Resultados live

- La conversación del perfil sintético calculator ejecutó `zaur_test_add` exactamente una vez con 17 y 25, registró la llamada en SQLite y devolvió `42`.
- JSON estructurado: una respuesta auxiliar no streaming de Ollama pasó JSON.parse, campos requeridos y el schema estricto; un campo extra no autorizado en `response_format` obtuvo HTTP 400. Esto no es una API general de respuestas estructuradas.
- El cliente mostró texto de un prompt largo antes de terminar inferencia. Ctrl-C mientras Ollama generaba cerró la solicitud con `zaur-live-chat: interrupted`.
- Solicitud posterior en la misma imagen respondió `ZAUR_SIGUE_OPERATIVO`: 6 deltas, primera salida 3,9572 s, última salida 4,2231 s, total 4,431 s, entrada/salida reportada 2.263/6 tokens, provider `custom`, fallback `null`, metadata de contexto 4096.
- El comando `zaur_isolated_runtime.py chat` no encontró el contenedor porque el smoke usó el nombre temporal `zaur-macos-isolated-website-c6bf2543`; al ejecutar el cliente dentro del container con `/usr/bin/python3` faltaba `websockets`. Se corrigió usando el intérprete Python del entorno Hermes fijado y la ruta ticketed live. El host no pudo conectar directamente a `127.0.0.1:11435` dentro del namespace privado, comportamiento esperado de `network=none`.

## Inventarios y escaneos

- Docker Scout 1.28.0 SPDX: 1.413 registros; 1.145 entradas `licenseDeclared=NOASSERTION`, 1.413 `licenseConcluded=NOASSERTION`; SHA-256 `83e4793df3125b0901abaefb841db716b928594f9075aab4d3164b3e7eda0367`.
- Docker Scout 1.28.0 CVEs: 835 paquetes indexados; 43 paquetes afectados, 123 advisory IDs únicos y 138 resultados SARIF incluyendo ubicaciones repetidas; SHA-256 `08f1aa5b80d37d57b16de45d4d797f4176906e5f2159343070b95f4931981742`.
- OSV-Scanner 2.7.1 source/locks: 3 paquetes afectados/12 ocurrencias; 10 findings del placeholder editable `hermes-agent@0.0.0`, dos filas del mismo GHSA-3924/CVE-2026-141514 para `minimatch@11.0.9` (lock + SBOM). Exit por findings.
- OSV license scan: 383 ocurrencias `UNKNOWN` antes de deduplicar; no es número de paquetes únicos.
- Website promocional ya no está en el árbol, no forma parte del runtime ni de ZAUR Web. Se conserva `engine/web/` (Hermes Webapp).
- Quarantine snapshot 2026-12-14 16:50 UTC: no vencida para `minimatch@11.0.12` (elegible 22 dic 18:07:54 UTC); no se cambió el lock ni la edad mínima.

## Evidencia asociada

- `zaur-website-removed-arm64.spdx.json`
- `zaur-website-removed-arm64.sarif.json`
- `osv-after-website-removal.txt`
- `osv-licenses-after-website-removal.txt`
- `website-removal.md`

Esta evidencia corresponde a ARM64 experimental sobre Docker Desktop; no verifica runtime Linux Mint/Ubuntu, runner hosted ni aislamiento desde un segundo dispositivo.
