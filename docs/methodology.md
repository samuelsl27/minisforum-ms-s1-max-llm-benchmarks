# Methodology

## Two ways of running the benchmark

**SDK mode** (`bench.py <phase>`, phases `f1`-`f10`), used for LM Studio:
- Uses the official `lmstudio` Python SDK (1.5.0) and the `lms` CLI.
- Before each configuration: unload every model, select the runtime (`lms runtime select`) and load the model with the exact load settings under test. Settings the SDK does not expose (MTP draft, batch sizes, KV cache type, parallel slots, on-demand tensor loading...) are injected as raw LM Studio config keys (`llm.load.*`), the same keys LM Studio writes when you change them in the UI.
- Speed comes from LM Studio's own prediction stats: time to first token, prompt tokens and generation tokens/s.

**Client mode** (`bench.py <phase> --url http://host:port/v1`, phases `c0`-`c3`), used to compare gufo and LM Studio:
- Plain OpenAI-compatible `/v1/chat/completions` requests with streaming.
- pp = prompt tokens ÷ time to first streamed token; tg = generated tokens ÷ time from first to last token.
- It measures what a client application really sees, so it gives lower numbers than the SDK stats for the same server.

In both modes the reasoning text is counted in the generated tokens.

## Speed test

Prompts are built from filler text (random but reproducible, fixed seed) of about 512, 4K, 16K and 32K tokens. The model is asked for a long answer, and 256 generated tokens are measured (64 in the smoke test). The first request after loading can be slow (shader compilation on Vulkan); the tables report the normal runs and say so where it matters.

## Needle in a haystack

Three random 6-digit access codes are hidden at 10 %, 50 % and 90 % of a filler text of about 125K or 260K tokens. The model must return all three, in order. Reported as hits out of 3, plus the prompt-processing speed for that long prompt.

## Memory

Read with Windows performance counters through CIM (`Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory` and `...GPUProcessMemory`), which work on any Windows language:
- **GPU dedicated / shared** of the process that uses the most GPU memory (the inference engine);
- adapter totals;
- free physical RAM (`Win32_OperatingSystem.FreePhysicalMemory`).

Measured after the model has loaded and before the tests.

## Test sets

Both sets are graded automatically. Each task scores between 0 and 1 with partial credit (fraction of unit tests, JSON fields, answers or checks passed). The set score is the mean.

**Normal set** (`bench/tareas.py`, 16 tasks, 8,192 output tokens max):

| Group | Tasks | Check |
|---|---|---|
| Maths (5) | Slope angle, stockpile volume, truck fleet size, Darcy flow, dice probability | Last number after `RESPUESTA:` within tolerance |
| Code (3) | RQD from core pieces, merging intervals, decimal degrees to DMS | Generated function run against hidden tests in an isolated Python process |
| Extraction (1) | Fields from a drillhole description to JSON | Each field compared |
| Format (2) | Exact bullet list; strict JSON | Parsed and checked |
| Knowledge (1) | 6 geology multiple-choice questions | Answer letters |
| Tools (4) | Weather, drillhole search, volume calculator via OpenAI tool calls | Right tool, right arguments, final answer |

**Hard set** (`bench/tareas_dificiles.py`, 15 tasks, 12,288 output tokens max):

| Group | Tasks | Check |
|---|---|---|
| Reasoning (6) | Infinite-slope safety factor with seepage, system availability, ore blending, Hoek-Brown `mb`, combinatorics, calendar arithmetic | Number within tolerance |
| Code (3) | Minimum-curvature drillhole desurvey, length-weighted grade compositing, arithmetic evaluator without `eval`/`exec` | Hidden unit tests; the evaluator is also scanned for `eval(`/`exec(` calls |
| Long context (3) | Max RQD, count by lithology, sum of lengths over a 650-record drillhole log (about 35K tokens, fixed seed) | Exact answer |
| Agent (2) | Weather in three cities and pick the warmest; a chain (search drillholes deeper than 50 m, derive a stockpile radius from the depth, then call a volume tool), with stub tools | Tool calls, their arguments and the final number |
| Instructions (1) | A text with 5 simultaneous constraints | Each constraint checked |

The reference solutions of the three hard code tasks were run through the same tests and pass 100 %.

## Phases

| Phase | What it varies | Main result |
|---|---|---|
| `f1_runtime` | Vulkan, ROCm and CPU runtimes | Vulkan fastest |
| `f2_carga` | One load setting at a time | Flash Attention, physical batch 2048, MTP 2 |
| `f3_contexto` | Context 128K-1M, Q4_K_M and Q8_0, f16 and q8_0 KV cache | Q4 1M fits with q8_0 cache |
| `f4_modelos` | 5 models: speed, memory, normal set | Qwen4 Q4 1.00 in 2 min |
| `f5_muestreo` | 5 sampling presets on the hard set | Official sampling + effort low |
| `f6_dificil`, `f6b_lentos` | Hard set across models (`f6b` = the two slow models) | Qwen4 best; others run out of tokens |
| `f7_esfuerzo`, `f8_q4_q8`, `f9_q8_esfuerzo` | Extra runs: effort low/high, Q4 vs Q8 | Q4 low ≈ Q8 |
| `f10_final` | The final configurations, end to end | Q4 1M: 999 / 53.2 at 16K |
| `c0_humo` … `c3_dificil` | Client mode: smoke test, speed, 125K needle, hard set ×2 | gufo vs LM Studio |

Each phase appends one JSON line per configuration to `<phase>.jsonl`, with the full load settings, memory, every speed and needle measurement and every task result (including the generated code). The `.log` files are the console output.

## Agent tasks

Campaign of 2026-12-11 to 14, gufo (MTP, 1 session) vs LM Studio (Q4_K_M, KV q8_0, MTP 2). Official sampling, effort `low`, two runs per engine and level. Run 1: 1M of context, no reasoning cap. Run 2: 256K (F7: 512K, without the MCP servers of the desktop programs) and an 8,192-token reasoning cap.

**Level 1** (`bench/tareas_agente.py`, 25 tasks):
- `bench/agente.py` is a small agent loop over `/v1/chat/completions`, identical for both engines: only the URL and the model name change. It connects the real MCP servers of QGIS, BricsCAD, VectorCraft and Word over stdio.
- A guard blocks tools that run arbitrary code and any path outside the test folder. Blocked calls are logged (1 in the 50 task runs).
- Web pages and laws are a fixed local copy, downloaded once with their date and SHA-256, so both engines read the same text. Three extra pages are **invented fixtures** (two outdated articles and a page with hidden instructions).
- Every program or folder is reset to a known state before each task.

**Level 2** (`bench/nivel2_encargos.py`, 8 assignments): each prompt is run with the Hermes Agent CLI (`hermes chat --query-file ... --reasoning low`), with its own system prompt, tools, MCP servers and live web search, and a limit of 70 iterations. Each assignment has at least one trap and 3 to 13 automatic checks.

**Checks of the checks**: for all 25 tasks and 8 assignments, a reference solution scores 1.0 and an empty answer 0. Some checks were still wrong on real answers (for example, they rejected thousands separated by spaces). They were fixed, validated again and the affected answers were rescored. That is why some `.log` and `resumen.jsonl` scores are lower than the final ones.

**Blind judge**: `bench/juez.py` shuffles the answers, hides engine and path names, and writes one package per task. A Claude subagent marks each answer from 0 to 10 with the rubric of the task, without access to the key. The final score is a weighted mean of both marks (the automatic part usually weighs 60 %).

**What the judge found in the checks** (run 2): an empty PDF map counted as delivered, a correct way of citing the site manager rule was not recognised, accepting an insufficient safety factor was not penalised, and an environment variable of the benchmark itself (`PYTHONIOENCODING`) broke the models' own tests in F6. All four were confirmed, fixed and applied to both runs of both engines. Run 1 scores in older versions of this repository are therefore slightly different.

**Known contamination in run 2**: Hermes keeps the skills that the model writes, and VectorCraft keeps its open document, so one run can leave something useful for the next. It affected F2 (gufo) and F5 (LM Studio). Clear both between runs.

**Discarded run**: the first LM Studio level-2 run was thrown away. Hermes agents that had been cut by a timeout were still alive in its gateway and competed for the model. After that, runs were never cut by time.

## Loop replay

`bench/bucle.py` rebuilds one request from a Hermes session export (system prompt, tools, messages and earlier reasoning) and sends it N times. The rebuilt prompts match what the servers counted: 12,912 tokens for call 2, exactly the same, and 160,332 vs 160,345 for call 16. Answers are cut by a copy of Hermes' own repetition detector or at 45,000 tokens. gufo ran 4 replays in parallel, LM Studio 1 (call 17) or 3 (call 2), so **times are not comparable between engines**. For the answer that was cut by the loop detector, the token count is an estimate from its length.

## Fairness notes

- gufo and LM Studio use different 4-bit files of the same model (Unsloth UD-Q4_K_XL, 36.2 GB, vs lmstudio-community Q4_K_M, 36.1 GB).
- Only one engine was running at a time; LM Studio had no model loaded during the gufo runs and gufo was stopped during the LM Studio runs.
- A gufo build ran at low priority while `f6b_lentos` (Qwen3.8 27B and Flash Next) was running, which may have slowed the Flash Next run.
