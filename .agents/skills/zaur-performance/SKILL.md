---
name: zaur-performance
description: Evalúa latencia, memoria, arranque y capacidad de inferencia local de ZAUR en el hardware objetivo sin descargas no autorizadas.
---

# Rendimiento de ZAUR

## Cuándo usarla

Úsala para elegir modelo/quantización/contexto, ajustar concurrencia, revisar gasto de RAM/CPU/GPU, latencia, energía o carga periódica.

## Flujo

1. Fija el escenario de usuario y calidad mínima; separa generación, llamadas a herramientas, extracción de adjuntos y red.
2. Registra hardware/firmware, SO/kernel, versión de Ollama/Hermes, modelo, quant, contexto, batch, hilos y concurrencia.
3. Separa cold start, carga del modelo, primera respuesta y rendimiento warm. Mide p50/p95 y fallos, no un solo promedio.
4. Mide RSS, memoria compartida/GPU, swap, temperatura, watts si están disponibles, tokens/s de prompt/generación y latencia end-to-end.
5. Repite con cargas representativas de correo corto/largo, adjunto, consulta web y resumen; usa contenido sintético.
6. Compara una variable cada vez. Ajusta contexto y concurrencia antes de escoger hardware/modelo por tamaño nominal.
7. No descargues modelos ni instalas herramientas de benchmark sin autorización explícita. Si el artefacto no existe, deja benchmark pendiente y describe el procedimiento.
8. Publica datos, límites e incertidumbre; no extrapoles el M5 al Ryzen/iGPU.

## Objetivos del proyecto

- Producción: mini-PC Ryzen AMD64, 32 GB RAM dual-channel, NVMe 512 GB.
- Desarrollo: Mac M5 24 GB y Ollama nativo; no es sustituto de la medición AMD64.
- Modelo IA local solamente. No permitir salida cloud cuando el rendimiento cae.
- Establecer presupuesto de memoria/contexto y tiempos máximos tras medir; no inventar números objetivo antes de la selección de hardware/modelo.

## Resultado esperado

Informe reproducible con hardware, versiones, exactitud/quant, configuración, metodología, percentiles, RAM pico, throughput, errores, temperatura/energía si aplica y recomendación condicionada.
