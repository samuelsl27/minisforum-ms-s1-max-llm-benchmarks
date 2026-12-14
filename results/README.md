# Results index

Files in `lmstudio-qwen4/` and `gufo-vs-lmstudio/`: each `.jsonl` file has one JSON line per configuration and run. It includes the date, the model, the runtime or server URL, every load setting, memory after loading, and every measurement:
- speed: `ttft_s`, `pp_tps`, `tg_tps`, tokens;
- needle hits (`aciertos`);
- each task with its score (`nota`), time, tokens and, for code tasks, the generated code.

Field names are in Spanish: `fase` phase, `nombre` configuration name, `fecha` date, `carga` load settings, `carga_s` load time, `muestreo` sampling preset, `mem_antes` / `mem_cargado` / `mem_tras_pruebas` memory before, after loading and after the tests, `velocidad` speed tests, `aguja` needle tests (`aciertos` = hits, `objetivo_tokens` = target prompt size), `tareas` tasks (`tarea`, `categoria`, `nota` score, `detalle` detail), `nota_media` mean score. The `.log` files are the console output of the same runs.

## `lmstudio-qwen4/`: LM Studio 0.4.30, SDK mode (2026-12-10)

| File | Content |
|---|---|
| `f1_runtime` | Vulkan vs ROCm vs CPU runtimes 2.86.1, Qwen4 Q4_K_M 64K |
| `f2_carga` | Load settings one at a time: Flash Attention, KV type, batch sizes, parallel slots, unified KV, on-demand tensors, mmap, MTP 2/3/4 |
| `f3_contexto` | Context 128K, 256K, 512K and 1M for Q4_K_M and Q8_0, f16 vs q8_0 KV; needle at 125K and 260K |
| `f4_modelos` | Speed, memory and the normal test set for 5 models |
| `f5_muestreo` | 5 sampling presets on the hard set (Qwen4 Q4) |
| `f6_dificil` | Hard set: Qwen4 Q4 and Q8 (effort high), Qwen3.6 35B A3B |
| `f6b_lentos` | Hard set: Qwen3.8 27B and Qwen3.8 Flash Next |
| `f7_esfuerzo` | Hard set, Qwen4 Q4 with effort low, 2 more runs |
| `f8_q4_q8` | Hard set, Qwen4 Q4 vs Q8 at effort high, 2 runs each |
| `f9_q8_esfuerzo` | Hard set, Qwen4 Q8 with effort low, 2 runs |
| `f10_final` | Final configurations: Q4 1M + KV q8_0 + 4 slots + MTP 2; Q8 256K |
| `tablas.md` | All tables generated from the `.jsonl` files by `bench/informe.py` |
| `llama_server_vulkan_carga_detallada.log` | Verbose load log of LM Studio's Vulkan `llama-server`: shows 42/42 layers offloaded and where each buffer goes |

## `gufo-vs-lmstudio/`: client mode over HTTP (2026-12-11)

| Folder | Server and configuration | Phases | Key result |
|---|---|---|---|
| `gufo_dflash2/` | gufo v0.41.0, DFlash2 speculative decoding, 256K × 4 sessions | `c0_humo`, `c1_velocidad`, `c2_aguja`, `c3_dificil` | 3142 / 67 at 16K; needle 3/3 at 2917 pp; hard set 0.88 |
| `gufo_mtp/` | gufo, MTP, 256K × 4 | `c1`, `c2`, `c3` | 3085 / 82 at 16K; needle 3/3 at 2708 pp; hard set 0.93 |
| `gufo_mtp_1m/` | gufo, MTP, 1M × 1 session (the configuration kept in use) | `c1` | 2967 / 71 at 16K |
| `lmstudio/` | LM Studio 0.4.30, Vulkan, Q4_K_M, 1M, KV q8_0, MTP 2, 4 slots | `c1`, `c2`, `c3` | 856 / 41 at 16K; needle 3/3 at 420 pp; hard set 0.80 |

`logs/`:

| File | What it is |
|---|---|
| `gufo_dflash2.log`, `lmstudio_cliente.log` | Benchmark console output |
| `servidor_dflash2.log`, `servidor_mtp.log` | gufo server log during the 256K × 4 runs: load, memory budget, each request |
| `servidor_mtp_1m_1.log` | 1M × 1: loads in 12 s |
| `servidor_mtp_1m_2.log` | 1M × 2: loads in 41 s, about 87 GB (spills into system RAM) |
| `servidor_mtp_1m_4.log` | 1M × 4: `load_failed` (each session reserves 24.5 GB) |
| `diagnose.txt` | `gufo diagnose`: PASS on gfx1151 with ROCm 10.1.0 (machine fingerprint removed) |

## `agent-tasks/`: real agent work, gufo vs LM Studio (2026-12-11 to 2026-12-14)

Scores, judge comments and console logs, in Spanish. `tarea` / `encargo` = task / assignment, `motor` = engine, `auto` / `nota_auto` = automatic score (0-1), `juez` = blind judge (0-10), `final` = combined score, `motivo_juez` = judge's reason, `llamadas` = tool calls, `fin` = how it ended.

| File | Content |
|---|---|
| `tablas.md`, `notas_finales.json` | **Level 1 final results**: 25 tasks, per block and per task |
| `gufo_p1.log`, `lmstudio_p1.log`, `gufo_p1/`, `lmstudio_p1/` | Level 1 console output with every check, and per-task summary |
| `validacion_comprobaciones.txt` | Check validation: reference solution = 1.0, empty answer = 0 |
| `tablas_nivel2.md`, `notas_finales_nivel2.json` | **Level 2 final results**: 8 assignments through Hermes Agent. Its last row includes F7, which has no LM Studio score in run 2; the README compares the means without F7 |
| `nivel2/*_p1.log`, `nivel2/*_p1/resumen.jsonl` | Level 2 console output and summary, **before** some checks were fixed: gufo F2 and F6 and LM Studio F5 show lower automatic scores than the final ones |
| `gufo_p2*.log`, `lmstudio_p2*.log`, `gufo_p2/`, `lmstudio_p2/`, `nivel2/*_p2*` | **Run 2** (`_p2`): console output and summaries, **before** the checks were fixed. They also include the runs that were cancelled for outside reasons (two of F7 and one of F5 in LM Studio); the final tables leave those out |
| `nivel2/gufo_p11/`, `nivel2/gufo_p12/` | F7 again with the 8,192-token reasoning cap |
| `bucle/bucle.jsonl` | Loop investigation: one line per replay (`hasta` 33 = call 17, 3 = call 2; `bucle` = exact loop; `razon_chars` = reasoning length; `tokens_salida` = output tokens, `s` = seconds). The last 2 lines (`gufo_lanzador_tope`) check the final launcher. The model's text was removed |
| `bucle/gufo_mtp.log`, `bucle/cadena.log` | Console output of the replays, of the hard set and of F7 with the cap |
| `bucle/dificil_tope8k/` | Hard set with the cap, 2 runs: 0.87 |

**Not published**: full conversations (they contain third-party web pages, complete laws and Hermes' system prompt), the delivered files and the judge packages.
