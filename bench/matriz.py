"""Matriz de configuraciones probadas (spec 010). Se edita entre fases con lo aprendido."""

Q4 = "qwen/qwen4-35b-a3b"  # variante por defecto = Q4_K_M
Q8 = "lmstudio-community/Qwen4-35B-A3B-GGUF/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf"
ROCM = "llama.cpp-win-x86_64-amd-rocm-avx2@2.86.1"
VULKAN = "llama.cpp-win-x86_64-vulkan-avx2@2.86.1"
CPU = "llama.cpp-win-x86_64-avx2@2.86.1"

# Muestreo. "sdk" = campos del SDK, "raw" = claves internas extra, "api" = cuerpo OpenAI
SAMPLING = {
    "oficial_thinking": {  # ficha de Qwen4 (modo razonamiento)
        "sdk": {"temperature": 1.0, "topPSampling": 0.95, "topKSampling": 20, "minPSampling": 0.0, "repeatPenalty": 1.0},
        "api": {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "repeat_penalty": 1.0},
    },
    "lmstudio_actual": {  # lo que había en el panel Model Parameters (captura del 2026-12-10)
        "sdk": {"temperature": 0.8, "topPSampling": 0.95, "topKSampling": 40, "minPSampling": 0.05, "repeatPenalty": 1.1},
        "raw": {"llm.prediction.reasoning.budgetTokens": {"checked": True, "value": 6024}},
        "api": {"temperature": 0.8, "top_p": 0.95, "top_k": 40, "min_p": 0.05, "repeat_penalty": 1.1},
    },
    "preciso": {  # temperatura baja, típica para código/agentes
        "sdk": {"temperature": 0.6, "topPSampling": 0.95, "topKSampling": 20, "minPSampling": 0.0, "repeatPenalty": 1.0},
        "api": {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "repeat_penalty": 1.0},
    },
    "oficial_no_thinking": {  # ficha de Qwen4 (sin razonamiento)
        "sdk": {"temperature": 0.7, "topPSampling": 0.8, "topKSampling": 20, "minPSampling": 0.0, "repeatPenalty": 1.0},
        "raw": {"llm.prediction.llama.presencePenalty": {"checked": True, "value": 1.5}},
        "api": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5,
                "reasoning_effort": "none"},
    },
    "esfuerzo_bajo": {  # oficial thinking con reasoning_effort=low
        "sdk": {"temperature": 1.0, "topPSampling": 0.95, "topKSampling": 20, "minPSampling": 0.0, "repeatPenalty": 1.0},
        "api": {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "repeat_penalty": 1.0, "reasoning_effort": "low"},
    },
}

def carga(ctx=65536, **kw):
    base = {
        "llm.load.contextLength": ctx,
        "llm.load.llama.acceleration.offloadRatio": 1.0,
        "llm.load.llama.flashAttention": True,
        "llm.load.numParallelSessions": 1,
        "llm.load.useUnifiedKvCache": True,
    }
    base.update(kw)
    return base

SPEED = [512, 4096, 16384, 32768]

FASES = {
    # F1: runtime (motor GGUF) con la misma carga
    "f1_runtime": [
        {"nombre": "rocm", "modelo": Q4, "runtime": ROCM, "carga": carga(), "velocidad": SPEED},
        {"nombre": "vulkan", "modelo": Q4, "runtime": VULKAN, "carga": carga(), "velocidad": SPEED},
        {"nombre": "cpu", "modelo": Q4, "runtime": CPU, "carga": carga(ctx=16384, **{"llm.load.llama.acceleration.offloadRatio": 0.0}), "velocidad": [512, 4096]},
    ],
}

# ---------------------------------------------------------------------------
# Fases 2-5. RT = runtime ganador de la fase 1 (se fija tras verla).
RT = VULKAN  # ganador de f1_runtime (2026-12-10)
S2 = [512, 16384]

def _f2(nombre, gen=256, **kw):
    return {"nombre": nombre, "modelo": Q4, "runtime": RT, "carga": carga(**kw), "velocidad": S2, "gen_tokens": gen}

FASES["f2_carga"] = [
    _f2("base"),
    {**_f2("base_rocm"), "runtime": ROCM},
    _f2("fa_off", **{"llm.load.llama.flashAttention": False}),
    _f2("kv_q8_0", **{"llm.load.llama.kCacheQuantizationType": {"checked": True, "value": "q8_0"},
                      "llm.load.llama.vCacheQuantizationType": {"checked": True, "value": "q8_0"}}),
    _f2("eval_512", **{"llm.load.llama.evalBatchSize": 512}),
    _f2("eval_4096", **{"llm.load.llama.evalBatchSize": 4096}),
    _f2("phys_1024", **{"llm.load.llama.physicalBatchSize": 1024}),
    _f2("phys_2048", **{"llm.load.llama.evalBatchSize": 4096, "llm.load.llama.physicalBatchSize": 2048}),
    _f2("paralelo_4", **{"llm.load.numParallelSessions": 4}),
    _f2("kv_unificada_off", **{"llm.load.useUnifiedKvCache": False}),
    _f2("lazy_on", **{"llm.load.lazyMode": "on"}),
    _f2("lazy_off", **{"llm.load.lazyMode": "off"}),
    _f2("mmap_off", **{"llm.load.llama.tryMmap": False}),
    _f2("mtp_off_gen512", gen=512),
    _f2("mtp_2", gen=512, **{"llm.load.speculativeDecoding.draftMtp": True, "llm.load.speculativeDecoding.draftMaxTokens": 2}),
    _f2("mtp_3", gen=512, **{"llm.load.speculativeDecoding.draftMtp": True, "llm.load.speculativeDecoding.draftMaxTokens": 3}),
    _f2("mtp_4", gen=512, **{"llm.load.speculativeDecoding.draftMtp": True, "llm.load.speculativeDecoding.draftMaxTokens": 4}),
]

# Ajustes ganadores de f2_carga (2026-12-10)
OPT = {"llm.load.llama.evalBatchSize": 4096, "llm.load.llama.physicalBatchSize": 2048,
       "llm.load.speculativeDecoding.draftMtp": True, "llm.load.speculativeDecoding.draftMaxTokens": 2}
KVQ8 = {"llm.load.llama.kCacheQuantizationType": {"checked": True, "value": "q8_0"},
        "llm.load.llama.vCacheQuantizationType": {"checked": True, "value": "q8_0"}}

def _f3(nombre, modelo, ctx, aguja=(), **kw):
    return {"nombre": nombre, "modelo": modelo, "runtime": RT, "carga": carga(ctx=ctx, **{**OPT, **kw}),
            "velocidad": S2, "aguja": list(aguja)}

FASES["f3_contexto"] = [
    _f3("q4_128k", Q4, 131072, [120000]),
    {**_f3("q4_128k_rocm", Q4, 131072, [120000]), "runtime": ROCM},
    _f3("q4_256k", Q4, 262144, [250000]),
    _f3("q4_256k_kvq8", Q4, 262144, [250000], **KVQ8),
    _f3("q4_512k", Q4, 524288),
    _f3("q4_1m", Q4, 1048576),
    _f3("q4_1m_kvq8", Q4, 1048576, **KVQ8),
    _f3("q8_128k", Q8, 131072, [120000]),
    _f3("q8_256k", Q8, 262144, [250000]),
    _f3("q8_512k", Q8, 524288),
    _f3("q8_1m", Q8, 1048576),
    _f3("q8_1m_kvq8", Q8, 1048576, **KVQ8),
]

BATCH = {"llm.load.llama.evalBatchSize": 4096, "llm.load.llama.physicalBatchSize": 2048}
MTP2 = {"llm.load.speculativeDecoding.draftMtp": True, "llm.load.speculativeDecoding.draftMaxTokens": 2}

def _f4(nombre, modelo, muestreo="oficial_thinking", **kw):
    return {"nombre": nombre, "modelo": modelo, "runtime": RT, "carga": carga(**{**BATCH, **kw}), "velocidad": S2,
            "tareas": True, "muestreo": muestreo, "max_tokens_tareas": 8192}

FASES["f4_modelos"] = [
    _f4("qwen4_q4", Q4, **MTP2),
    _f4("qwen4_q8", Q8, **MTP2),
    _f4("qwen3.6_35b_a3b", "qwen/qwen3.6-35b-a3b"),
    _f4("qwen3.8_27b", "qwen/qwen3.8-27b", **MTP2),
    _f4("qwen3.8_flash_next", "qwen3.8-flash-next", **{"llm.load.llama.acceleration.offloadRatio": 0.8958333333333334,
                                                       "llm.load.llama.keepModelInMemory": False}),
]

FASES["f5_muestreo"] = [
    {**_f4("q4_" + m, Q4, muestreo=m, **MTP2), "velocidad": []}
    for m in ("oficial_thinking", "lmstudio_actual", "preciso", "esfuerzo_bajo", "oficial_no_thinking")
]

# ---------------------------------------------------------------------------
# La batería normal se quedó corta (Qwen4 Q4 sacó 1,0). f5 y f6 usan la batería difícil.
def _dif(nombre, modelo, muestreo="oficial_thinking", reps=1, **kw):
    return {"nombre": nombre, "modelo": modelo, "runtime": RT, "carga": carga(**{**BATCH, **kw}), "velocidad": [],
            "tareas": True, "suite": "dificil", "repeticiones": reps, "muestreo": muestreo, "max_tokens_tareas": 12288}

FASES["f5_muestreo"] = [_dif("q4_" + m, Q4, muestreo=m, **MTP2)
                        for m in ("oficial_thinking", "lmstudio_actual", "preciso", "esfuerzo_bajo", "oficial_no_thinking")]

FASES["f6_dificil"] = [
    _dif("qwen4_q4", Q4, reps=2, **MTP2),
    _dif("qwen4_q8", Q8, reps=2, **MTP2),
    _dif("qwen3.6_35b_a3b", "qwen/qwen3.6-35b-a3b"),
    _dif("qwen3.8_27b", "qwen/qwen3.8-27b", **MTP2),
    _dif("qwen3.8_flash_next", "qwen3.8-flash-next", **{"llm.load.llama.acceleration.offloadRatio": 0.8958333333333334,
                                                        "llm.load.llama.keepModelInMemory": False}),
]

# f7: más repeticiones del esfuerzo de razonamiento bajo (en f5 fue el mejor con una sola pasada)
FASES["f7_esfuerzo"] = [_dif("q4_esfuerzo_bajo", Q4, muestreo="esfuerzo_bajo", reps=2, **MTP2)]

# f8: confirmar Q4 frente a Q8 en la batería difícil (en f6, Q8 0,975 frente a Q4 0,833 con 2 repeticiones)
FASES["f8_q4_q8"] = [_dif("qwen4_q4", Q4, reps=2, **MTP2), _dif("qwen4_q8", Q8, reps=2, **MTP2)]

# f9: Q8 con esfuerzo bajo (en f7, Q4 con esfuerzo bajo sacó 0,93 / 0,93)
FASES["f9_q8_esfuerzo"] = [_dif("qwen4_q8_esfuerzo_bajo", Q8, muestreo="esfuerzo_bajo", reps=2, **MTP2)]
# Los modelos lentos de f6 se pasan a su propia fase, que se lanza después de aplicar la configuración
FASES["f6b_lentos"] = [c for c in FASES["f6_dificil"] if c["nombre"] in ("qwen3.8_27b", "qwen3.8_flash_next")]
FASES["f6_dificil"] = [c for c in FASES["f6_dificil"] if c["nombre"] not in ("qwen3.8_27b", "qwen3.8_flash_next")]

# f10: validar la combinación final exacta (parallel 4 + MTP + contexto máximo), que no se había probado junta
FINAL_Q4 = carga(ctx=1048576, **{**BATCH, **MTP2, **KVQ8, "llm.load.numParallelSessions": 4})
FINAL_Q8 = carga(ctx=262144, **{**BATCH, **MTP2, "llm.load.numParallelSessions": 4})
FASES["f10_final"] = [
    {"nombre": "final_q4_1m", "modelo": Q4, "runtime": RT, "carga": FINAL_Q4, "velocidad": [512, 4096, 16384, 32768], "aguja": [120000]},
    {"nombre": "final_q8_256k", "modelo": Q8, "runtime": RT, "carga": FINAL_Q8, "velocidad": [512, 4096, 16384, 32768], "aguja": [120000]},
]

# ---------------------------------------------------------------------------
# Spec 011: modo cliente (bench.py <fase> --url ... --res results\gufo-vs-lmstudio).
# El servidor (gufo o LM Studio) ya tiene el modelo cargado; aquí solo van las pruebas.
def _cli(nombre, **kw):
    return {"nombre": nombre, "muestreo": "esfuerzo_bajo", **kw}

FASES["c1_velocidad"] = [_cli("velocidad", velocidad=[512, 16384, 32768], gen_tokens=256)]
FASES["c2_aguja"] = [_cli("aguja_125k", aguja=[120000])]
FASES["c3_dificil"] = [_cli("dificil_esfuerzo_bajo", tareas=True, repeticiones=2, max_tokens_tareas=12288)]
FASES["c0_humo"] = [_cli("humo", velocidad=[512], gen_tokens=64)]
