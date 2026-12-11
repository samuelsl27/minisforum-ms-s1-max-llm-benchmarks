# Investigación web: Qwen4 35B A3B en Strix Halo con LM Studio

> Consultado el 2026-12-10 por un subagente de Claude Code. Lo que no está comprobado se marca como **hipótesis**.

## 1. Parámetros de muestreo oficiales

Fuentes: ficha de Qwen en Hugging Face (https://huggingface.co/Qwen/Qwen4-35B-A3B), Unsloth (https://unsloth.ai/docs/models/qwen4) y la receta de vLLM (https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B.md). Las tres coinciden.

| Modo | temp | top_p | top_k | min_p | presence | repetition |
|---|---|---|---|---|---|---|
| Thinking (Unsloth lo recomienda también para código y agentes) | 1.0 | 0.95 | 20 | 0.0 | 0.0 | 1.0 |
| Non-thinking | 0.7 | 0.80 | 20 | 0.0 | 1.5 | 1.0 |

- El propio GGUF trae `general.sampling.temp = 1.0`, `top_p = 0.95` y `top_k = 20`, comprobado con `gguf` el 2026-12-10.
- La ficha no da valores propios para código ni para herramientas. Avisa de que en tareas agénticas un esfuerzo de razonamiento bajo puede gastar más tokens por los reintentos. Niveles de esfuerzo: xhigh, high (por defecto), low y off.
- Contexto nativo: 1.048.576 tokens. Ninguna fuente menciona YaRN ni escalado RoPE. **Hipótesis:** no hace falta tocar RoPE.
- Arquitectura (según vLLM): Gated DeltaNet intercalado con atención dispersa en proporción 3:1, MoE (256 expertos, 8 activos), unos 20B de embeddings n-grama («engram») y una cabeza MTP de unos 2B.
- MTP en llama.cpp: con `--spec-draft-n-max 2` da unas 1,3x; con 3 y 4 iba más lento.

## 2. ROCm frente a Vulkan en Strix Halo (todas las fuentes son de Linux)

- Qwen4 con ROCm (https://akitaonrails.com/en/2026/12/04/llm-open-source-benchmark-qwen-4-35b-the-new-champion/):
  - UD-IQ4_NL genera 44,8 tok/s sin MTP y 62,9 con MTP; baja a unos 34 tok/s con 101K de contexto.
  - Prefill de 974 tok/s con 32K de prompt.
  - Opciones: `-fa on`, `-ctk/-ctv q8_0`, `-np 1`, direct-io en lugar de mmap y `GGML_HIP_NO_VMM=1`.
- Familia 35B-A3B en Q8 (https://forum.level1techs.com/t/strix-halo-llm-inference-notes/249466/9):
  - Contexto vacío: ROCm 46,2 tok/s frente a 32,7 de Vulkan.
  - Contexto de 76K: ROCm 16,6 frente a 28,9 de Vulkan. Vulkan se degrada menos al llenarse el contexto.
- Qwen3-30B-A3B (kyuz0, https://raw.githubusercontent.com/kyuz0/strixhalo-homelab/HEAD/AI/llamacpp-performance.md):
  - Con contexto corto gana Vulkan RADV; con contexto largo da más prefill ROCm.
  - Desaconseja mmap con ROCm (la carga es más lenta).
- visorcraft (https://github.com/visorcraft/strix-halo-llm-perf): Vulkan para generar en interactivo, ROCm para prefill y lotes.
- **Hipótesis:** con el driver Vulkan de AMD para Windows los resultados pueden ser otros. Por eso se mide en este PC.

## 3. Calidad de la cuantización

- Pesos de Qwen3.5-35B-A3B (https://huggingface.co/AesSedai/Qwen3.5-35B-A3B-GGUF):
  - Q8_0: PPL +0,025 %, KLD 0,0045.
  - Q4_K_M: PPL +0,41 %, KLD 0,0099.
- Caché KV en q8_0: la comunidad habla de un cambio de PPL inferior al 0,1 % (https://github.com/ggml-org/llama.cpp/issues/21385). Aun así, el contexto largo es más sensible a cuantizar la caché (https://arxiv.org/pdf/2402.18158).

## 4. Ajustes de LM Studio

- **Max Concurrent Predictions:** peticiones en paralelo (continuous batching); por defecto 4 (https://lmstudio.ai/docs/app/advanced/parallel-requests).
- **Unified KV Cache:** reparte la memoria del contexto entre las peticiones sin cupos fijos (https://lmstudio.ai/blog/0.4.0).
- **Context Checkpoints:** equivale a `--ctx-checkpoints`. En modelos híbridos o recurrentes evita reprocesar todo el prompt en cada turno (https://github.com/ggml-org/llama.cpp/issues/21383).
- **On-Demand Tensor Loading:** **hipótesis**: equivale a `--lazy-mode`, que deja el engram en disco. Clave interna `llm.load.lazyMode`.
- **MoE Expert Cache:** sin documentar. **Hipótesis:** con memoria unificada aporta poco.
- **MTP:** LM Studio lo admite desde la 0.4.22 (https://lmstudio.ai/changelog/lmstudio).
