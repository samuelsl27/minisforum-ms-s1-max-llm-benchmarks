# Benchmark code

Python 3.13. Comments, prompts and result field names are in Spanish.

| File | Purpose |
|---|---|
| `lmsb.py` | Shared helpers: patches the `lmstudio` SDK to send raw load and prediction keys, selects the runtime (`lms runtime select`), unloads models, loads with given settings, runs a prediction and returns timing and MTP draft stats, reads GPU/RAM memory from Windows performance counters |
| `tareas.py` | Normal test set (16 tasks) and its graders; runs generated code in an isolated Python process |
| `tareas_dificiles.py` | Hard test set (15 tasks): reasoning, code with tests, long context over a 650-record log, agent tool chains, multi-constraint instructions |
| `matriz.py` | Every phase and configuration (`f1_runtime` … `f10_final`, `c0_humo` … `c3_dificil`) and the sampling presets (`SAMPLING`) |
| `bench.py` | Runs a phase and appends results to `<results>/<phase>.jsonl` |
| `cliente.py` | Client mode: measures any OpenAI-compatible server over HTTP with streaming |
| `informe.py` | Builds `results/lmstudio-qwen4/tablas.md` from the `.jsonl` files |

## Setup

```powershell
uv venv -p 3.13 ..\.venv
uv pip install -p ..\.venv\Scripts\python.exe lmstudio gguf requests pyyaml
$env:PYTHONIOENCODING = "utf-8"
```

## SDK mode (LM Studio)

```powershell
..\.venv\Scripts\python.exe bench.py f2_carga                 # one phase
..\.venv\Scripts\python.exe bench.py f4_modelos --solo qwen4_q4  # only some configurations
..\.venv\Scripts\python.exe informe.py
```

- **It unloads every loaded model and changes LM Studio's selected runtime.** Do not run it while you use LM Studio.
- Model keys in `matriz.py` (`Q4`, `Q8` and the others) are those of the test machine; change them to match `lms ls`.
- `lms.exe` is expected at `%USERPROFILE%\.lmstudio\bin\lms.exe`.
- Results go to `../results/lmstudio-qwen4/` unless you pass `--res`.

## Client mode (any OpenAI-compatible server)

```powershell
# gufo or llama-server already running; LM Studio with no model loaded
..\.venv\Scripts\python.exe bench.py c1_velocidad --url http://127.0.0.1:8080/v1 --res ..\results\my-gufo-run
# LM Studio, JIT-loading a model by id
..\.venv\Scripts\python.exe bench.py c3_dificil --url http://127.0.0.1:1234/v1 --modelo qwen/qwen4-35b-a3b --res ..\results\my-lmstudio-run
```

Phases: `c0_humo` (smoke test), `c1_velocidad` (512 / 16K / 32K prompts), `c2_aguja` (125K needle), `c3_dificil` (hard set, 2 runs, effort low).

## Agent tasks (gufo vs LM Studio in real work)

These scripts drive real programs, so they need more than a model server: QGIS 4 and BricsCAD open with their MCP servers, plus MCP servers for VectorCraft and Word, and Hermes Agent for level 2. The MCP launchers are in `LANZADORES` (`agente.py`); the test folder is `C:\IA_Pruebas\spec012`. **Adapt both to your PC.** Read them as a reference more than as a ready-made tool.

| File | Purpose |
|---|---|
| `preparar_spec012.py` | Downloads the laws (BOE), the building code and the web pages once, with SHA-256, and writes the three invented pages |
| `datos_spec012.py`, `nivel2_datos.py` | Synthetic data (GIS, drawings, drillholes, reports, code projects) and reference answers. Names of companies, sites and concessions in them are fictional |
| `agente.py` | Agent loop with real MCP servers, a guard for tools and paths, and a full log |
| `herramientas_banco.py` | Own tools: sandbox files and tests, offline web, law search |
| `tareas_agente.py`, `agente_bench.py` | The 25 level-1 tasks with their checks, and the runner: `--url ... --motor gufo --pasada 1 [--solo A1,B2]` |
| `nivel2_encargos.py`, `nivel2_hermes.py` | The 8 level-2 assignments and their runner through the Hermes CLI. `--sin-apps` leaves QGIS and BricsCAD alone |
| `nivel2_repuntuar.py` | Scores finished level-2 runs again after a check is fixed |
| `validar_spec012.py`, `nivel2_validar.py` | Check the checks with reference and empty answers |
| `juez.py` | Blind judging: `preparar` / `combinar` (level 1), `preparar_n2` / `combinar_n2` (level 2) |
| `bucle.py`, `bucle_informe.py` | Replays one request of a Hermes session N times and summarises it. **The original session export is not included**: use one of your own |
| `repetition_guard_hermes.py` | Hermes' loop detector (MIT, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)) |

Extra packages: `mcp shapely ezdxf python-docx pypdf scipy numpy`.

**Warnings**
- Level 1 clears the project open in QGIS and opens test drawings in BricsCAD. Do not run it over your own work.
- `nivel2_hermes.py` lets the agent use a terminal and starts `gufo/gufo-server.bat`, which now caps reasoning at 8,192 tokens. To repeat the published runs, start gufo first with `gufo-server.bat mtp 1048576 1 -1`.
