# Investigación: ¿gufo como runtime GGUF de LM Studio?

> Consultado el 2026-12-10 por un subagente de Claude Code, sin instalar nada. Repositorio: https://github.com/gufo-org/gufo

## Qué es
- Motor de inferencia hecho solo para AMD Strix Halo (gfx1151), el mismo chip de este PC. Licencia MIT.
- **No es un fork de llama.cpp.** Toma ideas y código de llama.cpp (formato GGUF), de forks para Strix Halo, de vLLM y de hipEngine (https://github.com/gufo-org/gufo/blob/main/docs/reference-projects.md).
- **Hipótesis:** está escrito en Rust y C++/HIP, por los ficheros que hay en el repositorio.
- Backend ROCm/HIP (TheRock 10.1.0); no tiene Vulkan.
- Windows: hay ZIP nativo (v0.41.0, 2026-12-08, 343 MB), pero para ellos Windows es solo un «development build target»; producción se compila en Linux (https://github.com/gufo-org/gufo/blob/main/BUILD-WINDOWS.md).
- Solo funciona con una lista cerrada de modelos y cuantizaciones:
  - Qwen3.8 27B y Qwen3.8 Flash-Next en UD-Q4_K_XL / Q8_K_XL de Unsloth.
  - Qwen4 35B-A3B.
  - **Qwen3.6 no está en la lista** (https://github.com/gufo-org/gufo/blob/main/docs/models/README.md).
- Servidor compatible con OpenAI y Anthropic (`/v1/chat/completions`, `/v1/responses`, `/v1/messages`). Escucha en 127.0.0.1, sin autenticación y con un modelo por proceso (https://github.com/gufo-org/gufo/blob/main/docs/server.md).

## Benchmarks publicados
Strix Halo con 128 GB, por HTTP, prompt de 2048 tokens y 128 generados (https://github.com/gufo-org/gufo/blob/main/docs/benchmarks.md).

| Modelo y modo | Lectura del prompt, tok/s (gufo / llama.cpp) | Generación, tok/s (gufo / llama.cpp) |
|---|---|---|
| Flash-Next Q4, autorregresivo | 1801 / 490 | 28,3 / 22,2 |
| Flash-Next Q4, MTP, texto variado | — | 35,8 / 31,7 |
| Flash-Next Q4, MTP, texto repetitivo | — | 116,9 / 48,1 |
| 27B Q4 | 649 / 358 | 12,4 / 12,1 |
| 27B Q8 | 479 / 337 | 7,2 / 7,2 |
| Flash-Next con 131K de contexto | 1557 / 145 | 27,9 / 8,0 |

- Qwen4 35B-A3B: unos 125–135 tok/s y unos 3300 tok/s de prefill, sin comparación con llama.cpp.
- Hasta qué punto son comparables:
  - La referencia es llama.cpp b11069 ROCm, no el runtime de LM Studio. **Hipótesis:** medido en Linux.
  - Las cifras más llamativas son con texto repetitivo.
- Ganancia creíble: prefill entre 1,4 y 3,7 veces más rápido (bastante más con contexto largo); generación igual o hasta un 25 % mejor.

## LM Studio y los runtimes de terceros
- Los runtimes son paquetes cerrados de LM Studio. No hay SDK ni documentación para motores de terceros; los enlaces con llama.cpp no son públicos (https://github.com/orgs/lmstudio-ai/repositories).
- En este PC, el runtime 2.86.1 trae su propio `llama-server.exe` y declara `engine_protocol_server.runtime_kind = "llama-server"` en `backend-manifest.json`, junto con módulos nativos cerrados (`llm_engine_rocm.node`, `liblmstudio_bindings_rocm.node`). Comprobado el 2026-12-10.
- El único truco comunitario conocido es cambiar `ggml-hip.dll` por una compilación propia **del mismo commit**, y sirve solo para builds de ggml/llama.cpp (https://github.com/likelovewant/ROCmLibs-for-gfx1103-AMD780M-APU/wiki/Unlock-LM-Studio-on-Any-AMD-GPU-with-ROCm-Guide).

## Veredicto (antes de medir)

> **Medido después en la spec 011** (`specs/011-gufo-servidor/informe.md`, 2026-12-11): compilado aquí desde el código, lee 3,5-6 veces y genera 1,5-2 veces más rápido que LM Studio con la misma calidad. Se adoptó como servidor aparte para Hermes y Bionic.
- **(a) Meter gufo como runtime dentro de LM Studio: no es viable.** Habría que reimplementar un protocolo cerrado de LM Studio y se rompería con cada actualización.
- **(b) gufo como servidor aparte (p. ej. `127.0.0.1:8080/v1`) con Hermes y Bionic apuntando a él: viable.** Esfuerzo de 2 a 4 horas.
  - Hace falta descargar los GGUF de Unsloth que admite: los de LM Studio no valen.
  - Riesgos: Windows es solo objetivo de desarrollo, el proyecto está en 0.x, carga un modelo por proceso y compite por la GPU con LM Studio y ComfyUI.
