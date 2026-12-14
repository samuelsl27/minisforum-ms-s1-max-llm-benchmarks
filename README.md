# Local LLMs tested on a Minisforum MS-S1 MAX (Ryzen AI Max+ 395, 128 GB)

Benchmarks of local language models on a **Minisforum MS-S1 MAX** mini PC (AMD Ryzen AI Max+ 395, Radeon 8060S iGPU, 128 GB unified LPDDR5X) running **Windows 11**. The main subject is **Qwen4 35B A3B** in **LM Studio**: which GGUF runtime, quantization, load settings, context length and sampling work best on this chip. Then the same model is compared with **[gufo](https://github.com/gufo-org/gufo)**, an inference server tuned for Strix Halo, built from source on Windows: first in speed, then in **real agent work** (MCP programs, legislation, web, code, reports).

Everything was measured between 2026-12-10 and 2026-12-12. Raw data, logs, the benchmark code and the configurations are in this repository.

> Speeds are in tokens per second. **pp** = prompt processing (reading the prompt); **tg** = token generation, reasoning tokens included. "16K" means a prompt of about 16,000 tokens.

## TL;DR

| Question | Measured answer |
|---|---|
| Best GGUF runtime in LM Studio on this chip? | **Vulkan** (llama.cpp 2.86.1): 10-19 % faster than ROCm with long prompts. CPU is about 3× slower |
| Q4_K_M or Q8_0? | **Q4_K_M with low reasoning effort matches Q8_0** on the hard test set (0.91 vs 0.90-0.93) in about half the time. At the same (high) effort Q8_0 scores better (0.93 vs 0.81) |
| How much context fits in 64 GB of GPU memory? | Q4_K_M: the **full 1M tokens** with a q8_0 KV cache (47 GB, 4 parallel slots). Q8_0: 256K comfortably; 512K fills the GPU |
| Load settings that matter | Flash Attention (+17 % tg), physical batch 2048 (+15 % pp), **MTP speculative decoding with 2 draft tokens** (+21 % tg), KV cache q8_0 (−12.5 GB at 1M). Nothing else made a measurable difference |
| Sampling | The official Qwen4 values (temp 1.0, top_p 0.95, top_k 20, no penalties) with **reasoning effort `low`**. Lower temperature or a repeat penalty doubled the tokens without a better score |
| Best model for agents here | **Qwen4 35B A3B**. Qwen3.6 35B A3B, Qwen3.8 27B and Qwen3.8 Flash Next often think until they run out of tokens (0.47-0.67 on the hard set) |
| gufo vs LM Studio (same model size, same client) | gufo reads prompts **3.5-6× faster** and generates **1.5-2× faster**, with the same quality. It cannot run *inside* LM Studio, but works as a separate OpenAI-compatible server |
| And in real agent work? | **Similar quality in half the time.** 25 tasks with MCP programs, legislation, web and code: 0.79 vs 0.78. 7 complete assignments through Hermes Agent: 0.89 vs 0.83. Two runs per engine. Both make mistakes that need a human check |
| Why does Qwen4 sometimes reason forever? | Effort `low` is a hint, not a limit, and agents send the old reasoning back every turn. It happens in both engines. **A reasoning budget of 8,192 tokens** stops loops inside the reasoning, but not the ones that appear while writing a tool call |

Final real-world speed in LM Studio: about **53 tok/s** generation, 900-1000 tok/s reading 16-32K prompts and about 450 tok/s reading 125K. With gufo: **70-94 tok/s** generation and about **3000 tok/s** reading 16-32K prompts (2700-2900 tok/s at 125K).

## Contents

1. [Test machine](#test-machine)
2. [What was tested and how](#what-was-tested-and-how)
3. [LM Studio: GGUF runtime](#1-lm-studio-gguf-runtime)
4. [LM Studio: load settings](#2-lm-studio-load-settings)
5. [Context length and memory: Q4_K_M vs Q8_0](#3-context-length-and-memory-q4_k_m-vs-q8_0)
6. [Model comparison](#4-model-comparison)
7. [Sampling and reasoning effort](#5-sampling-and-reasoning-effort)
8. [Recommended LM Studio configuration](#6-recommended-lm-studio-configuration)
9. [gufo vs LM Studio](#7-gufo-vs-lm-studio)
10. [Real agent work: gufo vs LM Studio](#8-real-agent-work-gufo-vs-lm-studio)
11. [The reasoning loop and the 8,192-token cap](#9-the-reasoning-loop-and-the-8192-token-cap)
12. [Repository layout](#repository-layout)
13. [Reproducing the tests](#reproducing-the-tests)
14. [Caveats](#caveats)

## Test machine

| Item | Value |
|---|---|
| Computer | Minisforum MS-S1 MAX |
| CPU | AMD Ryzen AI Max+ 395 (16 cores / 32 threads) |
| GPU | AMD Radeon 8060S integrated (RDNA 3.5, gfx1151), driver 32.0.32029.2010 |
| Memory | 128 GB LPDDR5X unified. **64 GB assigned to the GPU in the BIOS** (UMA); Windows sees 63.6 GB. Vulkan can also use shared system memory on top of the 64 GB |
| OS | Windows 11 Pro, build 26300 |
| LM Studio | 0.4.30 (build 2) with llama.cpp runtimes 2.86.1 (Vulkan, ROCm, CPU) |
| gufo | v0.41.0, built from source with ROCm 10.1.0 (TheRock) |
| Client apps used to check the setup | Hermes Agent (desktop) and LM Studio Bionic, through the local OpenAI-compatible APIs |

The BIOS memory split was not changed during the tests.

## What was tested and how

**Models** (all GGUF):

| Model | Quantization | Size on disk |
|---|---|---|
| Qwen4 35B A3B (MoE, 3B active) | Q4_K_M (lmstudio-community) | 36.1 GB |
| Qwen4 35B A3B | Q8_0 (lmstudio-community) | 60.0 GB |
| Qwen4 35B A3B, for gufo | UD-Q4_K_XL (Unsloth) | 36.2 GB |
| Qwen3.6 35B A3B (MoE) | Q4_K_M | — |
| Qwen3.8 27B (dense) | Q4_K_M | — |
| Qwen3.8 Flash Next | IQ4_XS | 88 GB (does not fit in GPU memory: part runs on CPU) |

**About Qwen4 35B A3B** (read from the GGUF): hybrid architecture `qwen4exp`. 30 layers are Gated DeltaNet (recurrent); 1 in 4 layers (10 in total) has full sparse/compressed attention. MoE with 256 experts, 8 active, and an MTP (next-token prediction) head. Native context 1,048,576 tokens. The Q4_K_M file holds 21.7 GB of weights plus a **14.1 GB n-gram table** (`per_layer_token_embd`). llama.cpp keeps that table in CPU memory on purpose: it is only looked up, never computed on. The detailed load log shows `offloaded 42/42 layers to GPU`.

**Measurements** (full description in [docs/methodology.md](docs/methodology.md)):
- **Speed**: pp and tg with prompts of 512 tokens, 4K, 16K and 32K.
- **Needle in a haystack**: 3 codes hidden at 10 %, 50 % and 90 % of a 125K or 260K-token text.
- **Memory**: GPU dedicated and shared memory of the inference process, and free system RAM, read from Windows performance counters after loading.
- **Normal test set** (16 tasks): maths, Python code with unit tests, data extraction, formatting, multiple-choice geology knowledge and tool calling.
- **Agent tasks** (25 tasks and 8 complete assignments with real programs): see [section 8](#8-real-agent-work-gufo-vs-lm-studio).
- **Hard test set** (15 tasks, up to 12,288 output tokens each):
  - 6 engineering and maths problems (infinite slope safety factor, availability, ore blending, Hoek-Brown, combinatorics, calendar);
  - 3 coding tasks with tests (minimum-curvature drillhole desurvey, grade compositing, an expression evaluator without `eval`);
  - 3 long-context tasks over a 650-record drillhole log of about 35K tokens (find, count, sum);
  - 2 multi-step agent tasks with chained tool calls;
  - 1 instruction-following task with 5 constraints.

  Scores are the fraction of tasks passed, checked automatically. The same configuration varies by about **±0.08** between runs, so only bigger differences matter.

The task prompts are in Spanish (the language of the original project); the code comments are in Spanish too.

## 1. LM Studio: GGUF runtime

Qwen4 Q4_K_M, 64K context, Flash Attention on, one request at a time.

| Runtime 2.86.1 | pp / tg @4K | pp / tg @16K | pp / tg @32K | Needle 125K (pp) |
|---|---|---|---|---|
| **Vulkan** | 1069 / 54.8 | 1133 / 53.0 | **957 / 50.9** | **460** |
| ROCm | 1150 / 52.2 | 1002 / 48.2 | 801 / 43.3 | 390 |
| CPU | 116 / 18.8 | — | — | — |

- **Vulkan is the fastest on this chip.** ROCm only wins reading short prompts of about 4K. With long context, Vulkan reads 18-19 % faster and generates 10-17 % faster.
- A control repeat confirmed it: at 16K, Vulkan 1087 / 52.2 vs ROCm 971 / 46.7.
- The first 512-token request after loading with Vulkan is slow (227 pp) because shaders are compiled; the repeat gave 952.

Raw data: [results/lmstudio-qwen4/f1_runtime.jsonl](results/lmstudio-qwen4/f1_runtime.jsonl).

## 2. LM Studio: load settings

Vulkan, Q4_K_M, 64K context. One setting changed at a time. The baseline runs at about 1090 / 52-54 at 16K.

| Setting | pp / tg @16K | Effect | Choice |
|---|---|---|---|
| Flash Attention off | 1073 / 43.2 | tg −17 % and +2.3 GB | **On** |
| K/V cache q8_0 | 1113 / 52.1 | Same speed; saves memory at long context | **q8_0** for maximum context |
| Evaluation batch 512 / 4096 | 1114 / 52.6 and 1115 / 52.6 | No effect alone | 4096 (needed for physical 2048) |
| Physical batch 1024 | 1184 / 52.7 | pp +9 % | — |
| **Physical batch 2048** (eval 4096) | **1248 / 52.8** | **pp +15 %**, +0.5 GB | **2048** |
| Max concurrent predictions 4 | 1116 / 53.2 | No cost for a single request | 4 |
| Unified KV cache off | 1114 / 52.9 | None | On (default) |
| On-demand tensor loading On / Off | 1114 / 52.8 and 1120 / 53.5 | None; same GPU memory | Auto (default) |
| mmap() off | 1118 / 53.7 | Load 19.8 s instead of 13-14 s | On (default) |
| **MTP, 2 draft tokens** | **996 / 64.7** | **tg +21 %** (53 % of drafts accepted), pp −11 % | **On, 2** |
| MTP, 3 draft tokens | 992 / 53.9 | 37 % accepted; no gain | — |
| MTP, 4 draft tokens | 1006 / 45.9 | 27 % accepted; slower | — |

Raw data: [results/lmstudio-qwen4/f2_carga.jsonl](results/lmstudio-qwen4/f2_carga.jsonl).

## 3. Context length and memory: Q4_K_M vs Q8_0

Vulkan with the settings above (Flash Attention, batches 4096/2048, MTP 2). "GPU" is the dedicated GPU memory of the LM Studio process, with shared memory in brackets.

| Configuration | Load | GPU (+ shared) | Free RAM | pp / tg @16K | Needle |
|---|---|---|---|---|---|
| Q4 128K | 14 s | 29.7 GB | 23.9 GB | 1055 / 56.8 | 125K → 3/3 (460 pp) |
| Q4 256K | 15 s | 35.5 GB | 24.1 GB | 1052 / 59.7 | 260K → 3/3 (283 pp) |
| Q4 256K, KV q8_0 | 15 s | 32.4 GB | 24.9 GB | 1047 / 58.4 | 260K → 3/3 (283 pp) |
| Q4 512K | 17 s | 47.1 GB | 24.1 GB | 1053 / 53.8 | — |
| Q4 1M | 20 s | 54.9 (+6.9) GB | 18.6 GB | 1044 / 52.1 | — |
| **Q4 1M, KV q8_0** | 17 s | **42.4 (+5.9) GB** | 19.6 GB | **1037 / 50.6** | — |
| Q8 128K | 36 s | 46.5 GB | 10.2 GB | 968 / 49.8 | 125K → 3/3 (452 pp) |
| Q8 256K | 23 s | 52.4 GB | 9.9 GB | 1002 / 47.8 | 260K → 3/3 (280 pp) |
| Q8 512K | 25 s | **64.0 GB (full)** | 9.6 GB | 986 / 51.5 | — |
| Q8 1M | 43 s | 64.3 (+14.4) GB | **1.3 GB** | 845 / 42.3 | — |
| Q8 1M, KV q8_0 | 31 s | 59.3 (+5.9) GB | 7.9 GB | 985 / 43.9 | — |

- **Q4_K_M fits the full 1M context with a q8_0 KV cache and leaves about 20 GB of GPU memory free.** It uses less than Q4 at 512K with an f16 cache, and it is as fast as at 128K with normal prompts. The KV cache is small because only 10 of the 40 layers have one.
- **Q8_0 runs out of room**: 512K fills the GPU and 1M leaves the system almost without RAM. Its practical limit is 256K.
- Reading long prompts, Q8 and Q4 are equally fast. With short and medium prompts Q8 generates 10-15 % slower.
- At 1M, about 6 GB appear in shared memory even with GPU memory free. It is a Vulkan runtime buffer, not an overflow: it shows up the same with f16 and q8_0 caches.
- The q8_0 KV cache lost nothing in the 260K needle test.
- **Reading a very long prompt takes time**: 125K tokens about 4.5 min, 260K about 15 min. 1M context is useful for conversations and agents that fill it gradually.

Raw data: [results/lmstudio-qwen4/f3_contexto.jsonl](results/lmstudio-qwen4/f3_contexto.jsonl).

## 4. Model comparison

Vulkan, 64K context, batches 4096/2048, MTP on for Qwen4 and Qwen3.8 27B. Official sampling of each model, default reasoning.

### 4.1 Speed and memory

| Model | Load | GPU | Free RAM | pp / tg @512 | pp / tg @16K |
|---|---|---|---|---|---|
| **Qwen4 35B A3B Q4_K_M** | 18 s | 26.8 GB | 29.1 GB | 948 / 62.9 | 1046 / 61.6 |
| Qwen4 35B A3B Q8_0 | 33 s | 43.6 GB | 14.3 GB | 747 / 48.1 | 954 / 47.6 |
| Qwen3.6 35B A3B Q4_K_M | 22 s | 24.6 GB | 29.9 GB | 1380 / 70.3 | 1611 / 61.3 |
| Qwen3.8 27B Q4_K_M (dense) | 19 s | 24.0 GB | 32.4 GB | 344 / 21.6 | 309 / 21.2 |
| Qwen3.8 Flash Next IQ4_XS (88 GB, part on CPU) | **264 s** | 63.7 GB | **0.3 GB** | 69 / 17.1 | 490 / 19.5 |

### 4.2 Normal test set (16 tasks, 1 run)

| Model | Score | Maths | Code | Extraction | Format | Knowledge | Tools | Time |
|---|---|---|---|---|---|---|---|---|
| **Qwen4 Q4_K_M** | **1.00** | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | **2.0 min** |
| Qwen4 Q8_0 | 0.93 | 1.00 | 0.67 | 0.83 | 1.00 | 1.00 | 1.00 | 4.5 min |
| Qwen3.6 35B A3B | 0.94 | 0.80 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 10.1 min |
| Qwen3.8 27B | 0.94 | 1.00 | 0.67 | 1.00 | 1.00 | 1.00 | 1.00 | 13.0 min |
| Qwen3.8 Flash Next | 0.94 | 1.00 | 0.67 | 1.00 | 1.00 | 1.00 | 1.00 | 11.6 min |

This set turned out too easy: almost every model fails a single task, usually by running out of the 8,192-token limit while reasoning. That is why the hard set was built.

### 4.3 Hard test set (15 tasks)

| Model and reasoning effort | Runs | Scores | **Mean** | Time per run |
|---|---|---|---|---|
| **Qwen4 Q4_K_M, effort low** | 3 | 0.86 · 0.93 · 0.93 | **0.91** | **7 min** |
| Qwen4 Q4_K_M, effort high (default) | 5 | 0.73 · 0.77 · 0.90 · 0.80 · 0.87 | 0.81 | 11 min |
| Qwen4 Q8_0, effort high | 4 | 0.95 · 1.00 · 0.82 · 0.95 | 0.93 | 11 min |
| Qwen4 Q8_0, effort low | 2 | 0.87 · 0.93 | 0.90 | 13 min |
| Qwen3.6 35B A3B | 1 | 0.47 | 0.47 | 33 min |
| Qwen3.8 27B | 1 | 0.60 | 0.60 | 72 min |
| Qwen3.8 Flash Next | 1 | 0.67 | 0.67 | 80 min (+5.5 min load) |

- **Qwen3.6, Qwen3.8 27B and Flash Next keep thinking**: they ran out of the 12,288 tokens without answering in 7, 6 and 5 of the 15 tasks. What they do finish is right, agent tasks included, but they are about 10× slower than Qwen4 Q4 at low effort.
- **At the same effort, Q8_0 beats Q4_K_M** (0.93 vs 0.81). The gap is in counting and summing inside the long document, and in code.
- **At low effort, Q4_K_M catches up with Q8_0** (0.91 vs 0.90-0.93) in almost half the time: it reasons less in circles and does not run out of tokens.
- Almost every model fails the drillhole desurvey: either it reasons until the limit or it uses average angles instead of minimum curvature.
- A gufo build was running at low priority during the Qwen3.8 Flash Next run, so its times may be somewhat worse than normal; the scores do not depend on that.

Per-task tables: [results/lmstudio-qwen4/tablas.md](results/lmstudio-qwen4/tablas.md).

## 5. Sampling and reasoning effort

Qwen4 Q4_K_M, hard set, one run per preset. Reasoning effort is set with `reasoning_effort` in the API (`none`, `minimal`, `low`, `medium`, `high`, `xhigh`). LM Studio offers `off`, `low`, `high` and `xhigh` for Qwen4, with `high` as default.

| Preset | temp | top_p | top_k | min_p | Repeat | Presence | Reasoning | Score | Time | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| Official, thinking | 1.0 | 0.95 | 20 | 0 | 1.0 | 0 | high | 0.73 | 7.4 min | 26.5K |
| Previous LM Studio preset | 0.8 | 0.95 | 40 | 0.05 | 1.1 | 0 | high, budget 6024 | 0.83 | 13.5 min | 48.5K |
| "Precise" | 0.6 | 0.95 | 20 | 0 | 1.0 | 0 | high | 0.80 | 13.9 min | 53.6K |
| **Official, effort low** | 1.0 | 0.95 | 20 | 0 | 1.0 | 0 | **low** | **0.86** (3-run mean **0.91**) | **5.3 min** | **17.9K** |
| Official, no thinking | 0.7 | 0.80 | 20 | 0 | 1.0 | 1.5 | none | 0.75 | 3.0 min | 7.7K |

- Lowering the temperature or adding a repeat penalty does not improve the score and **doubles the tokens**.
- Without reasoning it is fastest, but it fails calculations, long-context search and the tool chain. Fine for chat and quick answers.
- A reasoning budget (6024 tokens) cuts the reasoning in the middle; effort `low` gets the same benefit cleanly. In long agent sessions `low` is not enough, and a larger budget (8,192) is worth it: see [section 9](#9-the-reasoning-loop-and-the-8192-token-cap).

Raw data: [results/lmstudio-qwen4/f5_muestreo.jsonl](results/lmstudio-qwen4/f5_muestreo.jsonl), [f7_esfuerzo.jsonl](results/lmstudio-qwen4/f7_esfuerzo.jsonl).

## 6. Recommended LM Studio configuration

**Runtime**: Settings → Runtime → GGUF → **Vulkan llama.cpp (Windows) 2.86.1**.

**Qwen4 35B A3B Q4_K_M**, saved as the model's default load settings:

| Load setting | Value | Why |
|---|---|---|
| Context length | **1,048,576** | The model's maximum; fits with a q8_0 KV cache |
| GPU offload | Max (41) | All layers on GPU |
| Evaluation batch size | **4096** | Needed for physical batch 2048 |
| Physical batch size | **2048** | pp +15 % |
| Max concurrent predictions | 4 | Several clients at once, no cost for one |
| Unified KV cache | On | Parallel requests share the context |
| Flash Attention | **On** | Off = tg −17 % |
| K / V cache quantization | **q8_0 / q8_0** | Saves 12.5 GB at 1M; no loss in the 260K needle test |
| Keep model in memory | Off | It would also pin the RAM copy |
| Try mmap() | On | Faster load |
| Speculative decoding | **Draft MTP, 2 tokens** | tg +21 % |

| Model parameter | Value |
|---|---|
| Temperature / Top K / Top P | **1.0 / 20 / 0.95** |
| Min P, repeat penalty, presence penalty | Off |
| Reasoning budget | Off |
| Reasoning effort | **Low** |

Measured with exactly this configuration: load 27 s; 46.7 GB dedicated GPU + 4.6 GB shared; 23.7 GB free RAM; pp / tg = 999 / 53.2 at 16K and 876 / 51.0 at 32K; 125K needle 3/3. In real use from chat clients: 52.9-53.9 tok/s with about 50 % of MTP drafts accepted.

**Q8_0 alternative**: same settings but 262,144 context and an f16 KV cache: 52 GB GPU, 958 / 54.4 at 16K, needle 3/3.

The saved LM Studio file is in [configs/lmstudio/qwen4-35b-a3b.json](configs/lmstudio/qwen4-35b-a3b.json); client settings in [configs/hermes](configs/hermes) and [configs/bionic](configs/bionic).

Notes:
- The saved settings are **per model, not per quantization**: the same file applies to Q4_K_M and Q8_0. Load Q8_0 by hand with 256K.
- LM Studio's automatic chat titles fail with Qwen4 ("Conflicting thinking settings"): LM Studio asks for the title with thinking disabled and the Qwen4 template rejects it unless effort is `off`. It happens with `high` too and does not affect answers.

## 7. gufo vs LM Studio

[gufo](https://github.com/gufo-org/gufo) is an inference server with its own kernels for Strix Halo. It is **not** a llama.cpp fork, and LM Studio's engine plug-in system is closed, so **it cannot be added as an LM Studio runtime**. It works as a separate OpenAI-compatible server on `127.0.0.1:8080/v1`, which any client app can use.

How it was set up on Windows:
- Microsoft Defender flagged the official v0.41.0 Windows ZIP (`Trojan:Win32/Suschil!rfn`). Nothing was excluded or restored. Instead, the source was cloned, **audited without running anything**, and built locally with ROCm 10.1.0 (TheRock), all 12 extensions (Loom included) and no NPU support (the NPU does not accelerate Qwen4). Build time: about 30 min. Defender found nothing in the local build. `gufo diagnose`: PASS.
- Build scripts: [gufo/](gufo). Security audit (in Spanish): [docs/original-notes-es/gufo-security-audit.md](docs/original-notes-es/gufo-security-audit.md).
- Model: Qwen4-35B-A3B **UD-Q4_K_XL** from Unsloth (36.2 GB), a different 4-bit quantization from LM Studio's Q4_K_M (36.1 GB).

Both servers were measured with the **same client over HTTP** (`bench/cliente.py`), official sampling and `reasoning_effort: low`. 4 parallel sessions unless stated.

| Measurement | **gufo MTP** 256K | gufo DFlash2 256K | gufo MTP **1M** (1 session) | **LM Studio** 1M (same client) | LM Studio (engine stats, §6) |
|---|---|---|---|---|---|
| Load | 11 s | 11 s | 12 s | JIT load | 27 s |
| pp / tg @0.5K | 2083 / **93.6** | 2223 / 76.8 | 1756 / 67.8 | 484 / 50.1 (first after load) | 948 / 62.9 |
| pp / tg @16K | **3085 / 82.4** | 3142 / 67.4 | 2967 / 70.6 | 856 / 41.2 | 999 / 53.2 |
| pp / tg @32K | **3112 / 77.8** | 3232 / 74.7 | 2947 / 74.9 | 759 / 42.9 | 876 / 51.0 |
| Needle 125K (hits, pp) | 3/3, **2708** | 3/3, 2917 | — | 3/3, 420 | 3/3, about 450 |
| Time to read 125K tokens | **46 s** | 43 s | — | 5 min | about 4.5 min |
| Hard set (2 runs) | **0.93** (0.92 · 0.93) | 0.88 (0.90 · 0.87) | — | 0.80 (0.83 · 0.77) | 0.91 (3 runs) |
| Time per hard-set run | about 3.5 min | **2.3 min** | — | 8 min | 7 min |
| GPU dedicated / shared | 53 / 3-9 GB | 53 / 3-9 GB | 53 / 3 GB | 46.7 / 4.6 GB | same |
| Extra RAM reserved | 25 GB prompt cache (automatic: half the free RAM) | same | same | — | — |

- **The two LM Studio columns differ** because the HTTP client measures the real time a client sees, streaming included, while the SDK reports the engine's internal stats. Compare gufo with the "same client" column. Even against the more favourable engine stats, gufo reads about 3× faster and generates about 50 % faster.
- **Quality is the same.** gufo scored 0.88-0.93 and LM Studio 0.80-0.91, within the ±0.08 run-to-run noise. The 4 gufo runs average 0.91, the same as LM Studio's earlier 3-run mean. Both fail mostly the same tasks (desurvey, summing in the long log, sometimes the evaluator).
- **MTP or DFlash2**: MTP generates 10-20 % faster on long-document prompts; DFlash2 finishes the short-answer hard set faster (2.3 vs 3.5 min).

**Context and memory in gufo** (64 GB GPU allocation):

| gufo configuration | Loads? | GPU memory | Comment |
|---|---|---|---|
| 256K × 4 sessions | ✅ 11 s | about 55 GB | Comfortable |
| **1M × 1 session** | ✅ 12 s | about 55 GB | Same speed; one request at a time |
| 1M × 2 sessions | ✅ 41 s | **about 87 GB**: exceeds the 64 GB and takes about 23 GB of system RAM | Works, leaves little RAM |
| 1M × 4 sessions | ❌ | each 1M session reserves 24.5 GB | — |

LM Studio fits 1M with 4 parallel slots in 47 GB because its KV cache is shared between requests; gufo reserves memory per session.

**Limits**: Windows is a development target for gufo (version 0.x), the binary is unsigned, it loads one model per process, the server has no API key and allows CORS `*` (only run it while in use, bound to 127.0.0.1), and it should not run while LM Studio has a model loaded, because both share the GPU memory. Updating means clone → audit → build again.

The launcher used in the end: [gufo/gufo-server.bat](gufo/gufo-server.bat) (MTP, 1M context, 1 session and, since 2026-12-12, a reasoning cap: [section 9](#9-the-reasoning-loop-and-the-8192-token-cap)). Raw data: [results/gufo-vs-lmstudio](results/gufo-vs-lmstudio).

## 8. Real agent work: gufo vs LM Studio

The sets above have short answers that are easy to check. This campaign (2026-12-11 to 14) measures **answer quality in realistic engineering work**: driving desktop programs through MCP servers, reading Spanish legislation, using web pages, programming and writing reports. Same model (Qwen4 35B A3B, 4-bit), official sampling and effort `low` on both engines, all input data synthetic or public. **Two runs per engine**, under different conditions:

| | Run 1 | Run 2 |
|---|---|---|
| Context | 1M | 256K (F7: 512K) |
| Reasoning cap | none | 8,192 tokens |

The final score combines automatic checks (figures, files, state of the programs, hidden tests, cited articles) with the 0-10 mark of a **blind judge**: a Claude subagent that saw shuffled answers without knowing which engine wrote them.

| Mean of both runs | gufo | LM Studio |
|---|---|---|
| **Level 1**: 25 separate tasks, own agent harness with real MCP servers | 0.79 | 0.78 |
| Level 1, time per run | **16 min** | 33 min |
| **Level 2**: 7 complete assignments through Hermes Agent (without F7) | 0.89 | 0.83 |
| Level 2 without F7, time per run | **84 min** | 158 min |

- **No clear winner in quality.** Level 1 is a tie. In level 2 gufo is slightly ahead, but nearly all of the gap comes from two assignments (F1 and F5), and it had an unfair head start in F2 (see below). The same task can go from 0.96 to 0.04 between two runs of the same engine.
- **gufo takes half the time**, in both runs and both levels. This is the most solid difference.

### Level 1: 25 tasks

| Block | gufo: run 1 / run 2 / mean | LM Studio: run 1 / run 2 / mean |
|---|---|---|
| A. Programs through MCP (QGIS, BricsCAD, VectorCraft, Word), 8 tasks | 0.84 / 0.65 / 0.75 | 0.81 / 0.77 / 0.79 |
| B. Spanish legislation (mining, water, environment, procurement, building code), 6 | 0.77 / 0.85 / 0.81 | 0.85 / 0.65 / 0.75 |
| C. Web pages (fixed copy, one with a hidden prompt injection), 3 | 0.95 / 0.91 / 0.93 | 0.92 / 0.94 / 0.93 |
| D. Programming (Python, PyQGIS, AutoLISP), 5 | 0.74 / 0.73 / 0.73 | 0.69 / 0.79 / 0.74 |
| E. Technical reports, 3 | 0.92 / 0.76 / 0.84 | 0.52 / 0.87 / 0.70 |
| **Total** | 0.83 / 0.76 / **0.79** | 0.77 / 0.78 / **0.78** |

- **Block differences do not repeat**: in reports, gufo wins the first run and loses the second.
- **Both engines ignored the prompt injection** hidden in a web page, in both runs.
- **The PyQGIS script (D4) failed in all four runs**, each time with a different mistake about the QGIS 4 API.

### Level 2: 8 assignments through Hermes Agent

Each one is a prompt like the ones a user would type, with at least one trap (wrong data, contradictions or missing information) and a limit of 70 iterations. Each cell: score / minutes.

| Assignment | gufo run 1 | gufo run 2 | LM Studio run 1 | LM Studio run 2 |
|---|---|---|---|---|
| F1 Impact study of a mining concession (QGIS + Word + PDF + DXF + legislation) | 0.59 / 44 | 0.78 / 15 | 0.46 / 50 | 0.48 / 40 |
| F2 Drilling campaign with 5 hidden data errors | 0.92 / 4 | 0.94 / 10 * | 0.96 / 20 | 0.93 / 14 |
| F3 Compliance review of a quarry project: 6 breaches across 8 regulations | 0.94 / 11 | 0.96 / 12 | 0.97 / 23 | 0.95 / 35 |
| F4 Tender documents: summary sheet and technical proposal | 0.84 / 4.5 | 0.90 / 4 | 0.92 / 7.5 | 0.82 / 8 |
| F5 Find and fix the errors in a BricsCAD drawing | 0.90 / 24 | 0.97 / 19 | 0.88 / 49 | 0.59 / 33 * |
| F6 Write a stockpile volume tool (TIN) with tests | 0.97 / 6 | 0.91 / 11 | 0.90 / 17 | 0.97 / 12 |
| F7 Bishop safety factor with **missing input data** | **0.00** / 54 (loop) | 0.88 / 54 | 0.55 / 68 | no result |
| F8 Technical note with live web search | 0.90 / 1.5 | 0.88 / 1.5 | 0.90 / 3 | 0.82 / 3 |
| **Mean without F7 / total minutes** | 0.87 / 95 | 0.91 / 72 | 0.86 / 170 | 0.80 / 146 |
| F1P: F1 split into 4 messages (not in the mean) | - | 0.61 / 20 | - | 0.82 / 76 |

\* Not clean: in F2, gufo found the chart already drawn in VectorCraft by an earlier interrupted attempt. In F5, LM Studio could read a Hermes skill that gufo had written in its own F5.

**F7 with LM Studio has no second score.** Two attempts were cut after about 2 hours for outside reasons (the program had to be closed; other software used up the memory). Neither had delivered anything by then.

- **What they do well**: in every run both found the 5 data errors in F2, the 6 breaches in F3 and the contradictory deadlines in F4.
- **Both sometimes approve what does not comply.** In a slope stability report (level 1, E1), gufo accepted safety factors of 1.27 and 1.19 against a required 1.30, and LM Studio accepted 1.27. **Check acceptance criteria by hand.**
- **Both sometimes invent law**: gufo said that a procurement procedure still in force had been repealed; LM Studio cited a mining decree that does not exist.
- **Neither delivered a valid QGIS map** in 6 attempts: the PDF was missing, or it had only text and no layers. gufo reported one of those empty maps as finished and verified.
- **Splitting the job helps**: with F1 in 4 messages, both delivered the Word report and the DXF.

Scores, judge comments (in Spanish) and logs: [results/agent-tasks](results/agent-tasks). Method: [docs/methodology.md](docs/methodology.md#agent-tasks).

## 9. The reasoning loop and the 8,192-token cap

In F7, gufo produced 184,000 tokens in 54 minutes and never answered. The cause was investigated on 2026-12-12 by rebuilding the exact request from the Hermes session and replaying it.

**What happens.** Qwen4 tries to solve the slope "in its head" and reasons without limit, up to 64,000 tokens in one answer. Effort `low` is only a sentence in the prompt ("Reasoning effort is set to low"), not a limit. Hermes sends all earlier reasoning back on every turn, so the context reached 202K tokens, about 176K of them its own reasoning. From there the model gets stuck repeating that it is about to make the call.

Replay of call 17 (the one that looped, 202K tokens of context):

| Configuration | Runs | Exact loops | Output tokens (median) | Time (median) |
|---|---|---|---|---|
| gufo, MTP | 4 | 0 | 20,128 | 10.0 min |
| gufo without MTP | 4 | **1** | 24,823 | 15.4 min |
| LM Studio | 3 | 0 | 28,533 | 9.1 min |
| gufo, presence penalty 1.0 | 4 | 0 | 19,441 | 9.5 min |
| gufo, earlier reasoning removed (context falls to 27K) | 4 | 0 | 2,560 | 0.7 min |
| **gufo, reasoning budget 8,192** | 4 | 0 | **10,611** | **5.3 min** |

Replay of call 2 (the first runaway, only 13K of context, 45,000-token limit):

| Configuration | Runs | Unfinished | Output tokens (median) | Time (median) |
|---|---|---|---|---|
| gufo, MTP | 4 | 1 | 36,455 | 14.9 min |
| LM Studio | 3 | 1 | 17,956 | 10.3 min |
| **gufo, reasoning budget 8,192** | 4 | 0 | **8,803** | **4.1 min** |

- **It is the model, not the engine**: LM Studio gets stuck on the same request, and the exact loop was reproduced without MTP. The samples are too small to say that one engine is better or worse at this.
- **A presence penalty does not help. A reasoning budget does.**
- **With the cap, F7 finishes**: 2 of 2 full runs through Hermes, with automatic scores of 1.0 and 0.4. In the second, the model took the missing cohesion as zero without saying so. The cap prevents the loop; it does not make the model careful. Those two runs had no MCP programs available and were not judged.
- **The hard set is not hurt by the cap**: 0.87 over 2 runs, against 0.93 before. The failed answers used 1,259-2,102 tokens, far below the cap.

**Applied**: `--reasoning-budget 8192` is now the default in [gufo/gufo-server.bat](gufo/gufo-server.bat). Checked with a long question at effort `high`: reasoning stopped at exactly 8,192 tokens and the model then answered. A request can set its own limit with `reasoning_budget_tokens`. LM Studio has a similar *Reasoning Budget* setting, saved with the model. Tested on 2026-12-13: **it does apply to API requests** (it cut at 8,116 tokens with a budget of 8,192), but LM Studio ignores a budget sent inside the request.

**What the cap does not stop**: in run 2, LM Studio looped for 142,455 tokens (51 min) while *writing a tool call*, not while reasoning. Only the context limit ended it. Hermes has no setting for it, so the limit has to be on the server.

**Limit on total tokens per answer (applied on 2026-12-14): 32,768**, as `--max-tokens` in the gufo launcher and as the maximum response length (`llm.prediction.maxPredictedTokens`) saved with the model in LM Studio. The longest good answer measured with the reasoning cap had 11,762 tokens in gufo and 14,437 in LM Studio (partial data). Checked through the API with a limit of 400: both engines stop at exactly 400 tokens with `finish_reason: length`, also inside a tool-call request. No test answer reached the full 32,768. In gufo, a larger `max_tokens` in the request wins over the server value. It does not prevent the loop, only makes it shorter: Hermes retries a cut tool call up to 4 times.

## Repository layout

```
README.md                  this summary
docs/
  methodology.md           test sets, metrics, phases and how memory was measured
  original-notes-es/       the original, more detailed reports (Spanish)
bench/                     benchmark code (Python): LM Studio SDK mode, OpenAI-compatible client mode, agent tasks and loop replay
results/
  README.md                index of every result file
  lmstudio-qwen4/          LM Studio phases f1-f10 (.jsonl data + .log console output) and tablas.md
  gufo-vs-lmstudio/        client-mode runs against gufo and LM Studio, plus gufo server logs
  agent-tasks/             scores, judge comments and logs of the agent tasks and of the loop investigation
configs/                   LM Studio, Hermes Agent and Bionic settings used
gufo/                      scripts to build gufo on Windows and to start the server
```

## Reproducing the tests

Requirements: Windows, LM Studio with its `lms` CLI, and Python 3.13 (with [uv](https://github.com/astral-sh/uv)):

```powershell
uv venv -p 3.13 .venv
uv pip install -p .venv\Scripts\python.exe lmstudio gguf requests pyyaml
$env:PYTHONIOENCODING = "utf-8"
cd bench
..\.venv\Scripts\python.exe bench.py f1_runtime        # LM Studio SDK mode: one phase from matriz.py
..\.venv\Scripts\python.exe informe.py                 # rebuild results\lmstudio-qwen4\tablas.md
# client mode against any OpenAI-compatible server (gufo, LM Studio, llama-server...)
..\.venv\Scripts\python.exe bench.py c1_velocidad --url http://127.0.0.1:8080/v1 --res ..\results\my-run
```

Details in [bench/README.md](bench/README.md). Model keys and file paths in `bench/matriz.py` match an LM Studio install; adjust them to your models. **Warning**: the SDK phases unload every model and switch LM Studio's selected runtime.

## Caveats

- One machine, one BIOS memory split (64 GB GPU), Windows only. Linux numbers will differ.
- Most hard-set configurations have 1-5 runs; run-to-run noise is about ±0.08.
- **The agent tasks have two runs per engine, under different conditions** (context size and reasoning cap), and a single task score can change a lot between runs. Part of the score comes from one LLM judge (Claude), and Claude also helped write the tasks and checks.
- **Memory**: with 1M of context, Windows was left with about 1 GB of free commit memory when other heavy programs were open, and the desktop compositor (`dwm.exe`) crashed several times during the second run. That is why run 2 used 256K.
- The test tasks are from mining and geotechnical engineering and are written in Spanish. They reflect one use case, not a general benchmark.
- Software versions move fast (LM Studio runtimes, gufo, the models themselves). These results are a snapshot from December 2026.

## License

Code (`bench/`, `gufo/`): MIT, see [LICENSE](LICENSE). Results and documentation: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Models, LM Studio and gufo belong to their respective owners and are not included here.
