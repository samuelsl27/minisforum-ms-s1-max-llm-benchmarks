"""Utilidades comunes del banco de pruebas de LM Studio (spec 010).

Carga modelos con cualquier ajuste de carga de LM Studio (claves internas
`llm.load.*`, las mismas que guarda la ventana con «Remember settings»),
mide memoria real de la GPU y lanza predicciones con estadísticas.
"""
from __future__ import annotations
import json, os, subprocess, time, random, string, datetime as dt
import lmstudio as lms
from lmstudio import _kv_config as kv

LMS_EXE = os.path.expandvars(r"%USERPROFILE%\.lmstudio\bin\lms.exe")
HOST = "127.0.0.1:1234"

# ---- parche: permitir claves internas que el SDK 1.5 no expone ----------------
# EXTRA_LOAD_FIELDS / EXTRA_PRED_FIELDS: listas [{"key": "llm.load....", "value": ...}]
EXTRA_LOAD_FIELDS: list[dict] = []
EXTRA_PRED_FIELDS: list[dict] = []
_orig_base = kv._to_kv_config_stack_base

def _patched_base(config, keymap):
    fields = _orig_base(config, keymap)
    extra = (EXTRA_LOAD_FIELDS if keymap is kv.TO_SERVER_LOAD_LLM else
             EXTRA_PRED_FIELDS if keymap is kv.TO_SERVER_PREDICTION else [])
    if extra:
        seen = {f["key"] for f in extra}
        fields = [f for f in fields if f["key"] not in seen] + [dict(f) for f in extra]
    return fields

kv._to_kv_config_stack_base = _patched_base

def set_pred_fields(d: dict):
    global EXTRA_PRED_FIELDS
    EXTRA_PRED_FIELDS = [{"key": k, "value": v} for k, v in d.items()]

_client = None
def client():
    global _client
    if _client is None:
        _client = lms.Client(HOST)
    return _client

def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def run_lms(*args, timeout=600):
    p = subprocess.run([LMS_EXE, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")

def select_runtime(name: str):
    """name p.ej. 'llama.cpp-win-x86_64-amd-rocm-avx2@2.86.1'"""
    return run_lms("runtime", "select", name)

def unload_all():
    run_lms("unload", "--all")
    time.sleep(3)

def gpu_mem_gb():
    """Memoria GPU (GB): dedicada total, compartida, del proceso que más usa, y RAM libre.
    Usa clases CIM (no dependen del idioma de Windows)."""
    ps = ("$a=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory;"
          "$d=($a|Measure-Object DedicatedUsage -Max).Maximum;$s=($a|Measure-Object SharedUsage -Max).Maximum;"
          "$p=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory|Sort-Object DedicatedUsage -Desc|Select-Object -First 1;"
          "$f=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
          "Write-Output ('{0} {1} {2} {3} {4}' -f $d,$s,$p.DedicatedUsage,$p.SharedUsage,$f)")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                             text=True, timeout=90).stdout.strip().split()
        g = lambda x: round(float(x) / 1e9, 2)
        return {"gpu_dedicada_gb": g(out[0]), "gpu_compartida_gb": g(out[1]),
                "proc_gpu_dedicada_gb": g(out[2]), "proc_gpu_compartida_gb": g(out[3]),
                "ram_libre_gb": round(float(out[4]) / 1024 / 1024, 2)}
    except Exception as e:  # noqa
        return {"error": str(e)}

def load(model_key: str, load_fields: dict, identifier="bench", ttl=None):
    """load_fields: {'llm.load.contextLength': 32768, ...} con claves internas."""
    EXTRA_LOAD_FIELDS[:] = [{"key": k, "value": v} for k, v in load_fields.items()]
    t0 = time.time()
    m = client().llm.load_new_instance(model_key, identifier, config={}, ttl=ttl)
    return m, round(time.time() - t0, 1)

def nonce(n=12):
    return "".join(random.choice(string.ascii_lowercase) for _ in range(n))

def predict(model, messages, pred: dict, timeout=1800, raw_pred: dict | None = None):
    """Devuelve dict con texto, razonamiento y estadísticas."""
    chat = lms.Chat()
    for m in messages:
        if m["role"] == "system":
            chat = lms.Chat(m["content"]) if not chat._messages else chat
        elif m["role"] == "user":
            chat.add_user_message(m["content"])
        else:
            chat.add_assistant_response(m["content"])
    set_pred_fields(raw_pred or {})
    t0 = time.time()
    r = model.respond(chat, config=pred)
    wall = time.time() - t0
    st = r.stats
    SEP = "__LM_STUDIO_INTERNAL_LSEP_SYNTHETIC_REASONING_END_"
    txt = r.content or ""
    reasoning = ""
    if SEP in txt:
        reasoning, rest = txt.split(SEP, 1)
        txt = rest.split("__", 1)[1] if "__" in rest else rest
    out = {
        "content": txt.strip(),
        "reasoning_chars": len(reasoning),
        "wall_s": round(wall, 2),
        "ttft_s": round(st.time_to_first_token_sec or 0, 3),
        "tg_tps": round(st.tokens_per_second or 0, 2),
        "prompt_tokens": st.prompt_tokens_count,
        "predicted_tokens": st.predicted_tokens_count,
        "stop_reason": st.stop_reason,
    }
    if out["ttft_s"] and out["prompt_tokens"]:
        out["pp_tps"] = round(out["prompt_tokens"] / out["ttft_s"], 1)
    for k in ("total_draft_tokens_count", "accepted_draft_tokens_count"):
        v = getattr(st, k, None)
        if v is not None:
            out[k] = v
    return out

def save_jsonl(path, rec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
