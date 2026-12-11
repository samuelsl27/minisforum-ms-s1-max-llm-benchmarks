"""Banco de pruebas de LM Studio (spec 010).

Uso:
  python bench.py <fase> [--solo nombre1,nombre2]
Las fases y configuraciones están en matriz.py. Cada resultado se añade como una línea
JSON a results\lmstudio-qwen4\\<fase>.jsonl
"""
from __future__ import annotations
import argparse, json, random, sys, time, traceback, os
sys.path.insert(0, os.path.dirname(__file__))
import lmsb, tareas, tareas_dificiles as td
from matriz import FASES, SAMPLING

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "lmstudio-qwen4")

PAL = ("talud roca arcilla sondeo caliza ensayo frente banco voladura pala camión acopio "
       "nivel freático permeabilidad cohesión fricción ángulo macizo junta familia rumbo buzamiento "
       "geotecnia cantera explotación estéril mineral ley tonelada perforación barreno detonador "
       "carga cuneta berma pista drenaje piezómetro inclinómetro deformación tensión resistencia "
       "compresión muestra testigo maniobra informe proyecto plano cota coordenada topografía "
       "volumen densidad humedad granulometría plasticidad límite consolidación asiento cimentación "
       "estabilidad factor seguridad método equilibrio superficie rotura círculo cuña vuelco caída").split()
CONN = "el la los las un una de del en con por para sobre entre tras según y o pero que se su sus muy más menos".split()

def filler(n_tokens: int, seed: int) -> str:
    rnd = random.Random(seed)
    out, approx = [], 0
    k = 0
    while approx < n_tokens:
        k += 1
        n = rnd.randint(8, 20)
        words = [rnd.choice(PAL) if i % 2 == 0 else rnd.choice(CONN) for i in range(n)]
        s = f"{k}. " + " ".join(words).capitalize() + f" ({rnd.randint(1, 999)},{rnd.randint(0, 99)} m)."
        out.append(s)
        approx += len(s) / 3.2
    return "\n".join(out)

def speed_tests(model, sizes, gen_tokens, pred, raw_pred):
    res = []
    # calentamiento
    lmsb.predict(model, [{"role": "user", "content": "Hola " + lmsb.nonce()}], {**pred, "maxTokens": 16}, raw_pred=raw_pred)
    for n in sizes:
        txt = filler(n, seed=n)
        msg = f"[{lmsb.nonce()}]\n{txt}\n\nEscribe un informe largo y detallado sobre el texto anterior."
        try:
            r = lmsb.predict(model, [{"role": "user", "content": msg}], {**pred, "maxTokens": gen_tokens}, raw_pred=raw_pred)
            r.pop("content", None)
            r["objetivo_tokens"] = n
        except Exception as e:
            r = {"objetivo_tokens": n, "error": str(e)[:300]}
        res.append(r)
        print("   speed", n, {k: r.get(k) for k in ("prompt_tokens", "pp_tps", "tg_tps", "ttft_s", "error")}, flush=True)
    return res

def needle_test(model, n_tokens, pred, raw_pred):
    rnd = random.Random(n_tokens + 7)
    codes = [str(rnd.randint(100000, 999999)) for _ in range(3)]
    parts = filler(n_tokens, seed=n_tokens + 1).split("\n")
    for i, frac in enumerate((0.1, 0.5, 0.9)):
        parts.insert(int(len(parts) * frac), f"Dato importante: el código de acceso de la caseta {i + 1} es {codes[i]}.")
    msg = ("\n".join(parts) + "\n\nEn el texto anterior hay tres códigos de acceso de casetas. "
           "Responde solo con los tres códigos, en orden de caseta 1, 2 y 3, separados por comas.")
    try:
        r = lmsb.predict(model, [{"role": "user", "content": msg}], {**pred, "maxTokens": 4096}, raw_pred=raw_pred)
        r["aciertos"] = sum(c in r["content"] for c in codes) / 3
        r["content"] = r["content"][:200]
    except Exception as e:
        r = {"error": str(e)[:300], "aciertos": 0}
    r["objetivo_tokens"] = n_tokens
    print("   aguja", n_tokens, {k: r.get(k) for k in ("prompt_tokens", "aciertos", "pp_tps", "error")}, flush=True)
    return r

def _ask(model_id, q, api, max_tokens):
    """Tareas de texto por la API OpenAI de LM Studio (la misma vía que Hermes y Bionic)."""
    j, w = tareas.chat_api(model_id, [{"role": "user", "content": q}], api, tools=False, max_tokens=max_tokens)
    msg = j["choices"][0]["message"]
    u = j.get("usage", {})
    ct = u.get("completion_tokens") or 0
    return {"content": msg.get("content") or "", "wall_s": w, "predicted_tokens": ct,
            "reasoning_chars": len(msg.get("reasoning_content") or msg.get("reasoning") or ""),
            "tps_aprox": round(ct / w, 1) if w else None,
            "stop_reason": j["choices"][0].get("finish_reason")}

def task_suite(model, model_id, pred, raw_pred, sampling_api, max_tokens):
    out = []
    def rec(tid, cat, score, r, det):
        out.append({"tarea": tid, "categoria": cat, "nota": round(score, 3), "detalle": det,
                    **{k: r.get(k) for k in ("wall_s", "tps_aprox", "predicted_tokens", "reasoning_chars", "stop_reason")}})
        print(f"   {tid:22s} {score:.2f}  {r.get('wall_s')} s  {r.get('predicted_tokens')} tok", flush=True)
    ask = lambda q: _ask(model_id, q, sampling_api, max_tokens)
    for tid, q, exp, tol in tareas.MATH:
        r = ask(q + tareas.SUFIJO_NUM)
        v = tareas.last_number(r["content"])
        rec(tid, "razonamiento", float(v is not None and abs(v - exp) <= tol), r, f"{v}")
    for tid, q, tests in tareas.CODE:
        r = ask(q)
        sc, det = tareas.run_python_tests(tareas.extract_code(r["content"]), tests)
        rec(tid, "codigo", sc, r, det)
    tid, q = tareas.EXTRACT
    r = ask(q); sc, det = tareas.score_extract(r["content"]); rec(tid, "extraccion", sc, r, det)
    for tid, q in tareas.FORMAT:
        r = ask(q); sc, det = tareas.score_format(tid, r["content"]); rec(tid, "instrucciones", sc, r, det)
    tid, q, _ = tareas.KNOW
    r = ask(q); sc, det = tareas.score_know(r["content"]); rec(tid, "conocimiento", sc, r, det)
    try:
        for tid, sc, w, usage, det in tareas.tool_tasks(model_id, {**sampling_api}):
            out.append({"tarea": tid, "categoria": "herramientas", "nota": sc, "wall_s": w,
                        "predicted_tokens": usage.get("completion_tokens"), "detalle": det})
            print(f"   {tid:22s} {sc:.2f}  {w} s", flush=True)
    except Exception as e:
        out.append({"tarea": "herramientas", "categoria": "herramientas", "nota": 0, "detalle": "error " + str(e)[:200]})
    return out

def task_suite_dificil(model_id, sampling_api, max_tokens):
    out = []
    def rec(tid, cat, score, r, det):
        out.append({"tarea": tid, "categoria": cat, "nota": round(score, 3), "detalle": str(det)[:300],
                    **{k: r.get(k) for k in ("wall_s", "tps_aprox", "predicted_tokens", "reasoning_chars", "stop_reason")}})
        print(f"   {tid:22s} {score:.2f}  {r.get('wall_s')} s  {r.get('predicted_tokens')} tok", flush=True)
    ask = lambda q: _ask(model_id, q, sampling_api, max_tokens)
    for tid, q, exp, tol in td.MATH:
        r = ask(q + td.SUF); v = tareas.last_number(r["content"])
        rec(tid, "razonamiento", float(v is not None and abs(v - exp) <= tol), r, v)
    for tid, q, tests in td.CODE:
        r = ask(q); code = tareas.extract_code(r["content"]); sc, det = tareas.run_python_tests(code, tests)
        rec(tid, "codigo", sc, r, det)
        out[-1]["codigo_generado"] = code[:4000]
    for tid, q, fn, exp in td.preguntas_largas():
        r = ask(q); rec(tid, "contexto_largo", fn(r["content"]), r, f"esperado {exp}; {r['content'][-80:]}")
    try:
        for tid, sc, w, det in td.agent_tasks(model_id, sampling_api):
            out.append({"tarea": tid, "categoria": "agente", "nota": round(sc, 3), "wall_s": w, "detalle": det})
            print(f"   {tid:22s} {sc:.2f}  {w} s", flush=True)
    except Exception as e:
        out.append({"tarea": "agente", "categoria": "agente", "nota": 0, "detalle": "error " + str(e)[:200]})
    tid, q = td.INSTR
    r = ask(q); sc, det = td.score_instr(r["content"]); rec(tid, "instrucciones", sc, r, det)
    return out

def run_config_cliente(fase, cfg, res_dir):
    """Modo cliente (spec 011): el servidor ya está arrancado con el modelo; no se carga ni descarga nada."""
    import cliente
    name = cfg["nombre"]
    print(f"\n=== [{fase}] {name} (cliente {cliente.BASE})  {lmsb.now()}", flush=True)
    rec = {"fase": fase, "nombre": name, "fecha": lmsb.now(), "url": cliente.BASE,
           "muestreo": cfg.get("muestreo", "esfuerzo_bajo"), "notas": cfg.get("notas", "")}
    try:
        ids = cliente.modelos()
    except Exception as e:
        rec["error"] = "sin /models: " + str(e)[:300]
        print("   ERROR:", rec["error"], flush=True)
        lmsb.save_jsonl(os.path.join(res_dir, f"{fase}.jsonl"), rec)
        return
    model_id = cfg.get("modelo") or ids[0]
    rec["modelo"], rec["modelos_servidor"] = model_id, ids
    rec["mem"] = lmsb.gpu_mem_gb()
    print("   modelo", model_id, rec["mem"], flush=True)
    api = SAMPLING[rec["muestreo"]]["api"]
    tareas.API = cliente.BASE + "/chat/completions"
    ask = lambda txt, mt: cliente.chat_stream(model_id, [{"role": "user", "content": txt}], api, mt)
    try:
        if cfg.get("velocidad"):
            ask("Hola " + lmsb.nonce(), 16)  # calentamiento
            rec["velocidad"] = []
            for n in cfg["velocidad"]:
                msg = f"[{lmsb.nonce()}]\n{filler(n, seed=n)}\n\nEscribe un informe largo y detallado sobre el texto anterior."
                try:
                    r = ask(msg, cfg.get("gen_tokens", 256)); r.pop("content", None); r["objetivo_tokens"] = n
                except Exception as e:
                    r = {"objetivo_tokens": n, "error": str(e)[:300]}
                rec["velocidad"].append(r)
                print("   speed", n, {k: r.get(k) for k in ("prompt_tokens", "pp_tps", "tg_tps", "ttft_s", "error")}, flush=True)
        if cfg.get("aguja"):
            rec["aguja"] = []
            for n in cfg["aguja"]:
                rnd = random.Random(n + 7)
                codes = [str(rnd.randint(100000, 999999)) for _ in range(3)]
                parts = filler(n, seed=n + 1).split("\n")
                for i, frac in enumerate((0.1, 0.5, 0.9)):
                    parts.insert(int(len(parts) * frac), f"Dato importante: el código de acceso de la caseta {i + 1} es {codes[i]}.")
                msg = ("\n".join(parts) + "\n\nEn el texto anterior hay tres códigos de acceso de casetas. "
                       "Responde solo con los tres códigos, en orden de caseta 1, 2 y 3, separados por comas.")
                try:
                    r = ask(msg, 4096); r["aciertos"] = sum(c in r["content"] for c in codes) / 3; r["content"] = r["content"][:200]
                except Exception as e:
                    r = {"error": str(e)[:300], "aciertos": 0}
                r["objetivo_tokens"] = n
                rec["aguja"].append(r)
                print("   aguja", n, {k: r.get(k) for k in ("prompt_tokens", "aciertos", "pp_tps", "error")}, flush=True)
        rec["mem_tras_pruebas"] = lmsb.gpu_mem_gb()
        if cfg.get("tareas"):
            rec["tareas"] = []
            for rep in range(cfg.get("repeticiones", 1)):
                res = task_suite_dificil(model_id, api, cfg.get("max_tokens_tareas", 12288))
                for x in res:
                    x["rep"] = rep + 1
                rec["tareas"] += res
            rec["nota_media"] = round(sum(x["nota"] for x in rec["tareas"]) / len(rec["tareas"]), 3)
            print("   NOTA MEDIA", rec["nota_media"], flush=True)
    except Exception as e:
        rec["error"] = traceback.format_exc()[-800:]
        print("   ERROR:", str(e)[:300], flush=True)
    lmsb.save_jsonl(os.path.join(res_dir, f"{fase}.jsonl"), rec)

def run_config(fase, cfg):
    name = cfg["nombre"]
    print(f"\n=== [{fase}] {name}  {lmsb.now()}", flush=True)
    rec = {"fase": fase, "nombre": name, "fecha": lmsb.now(), "modelo": cfg["modelo"],
           "runtime": cfg.get("runtime"), "carga": cfg["carga"], "muestreo": cfg.get("muestreo", "oficial_thinking")}
    if cfg.get("runtime"):
        code, out = lmsb.select_runtime(cfg["runtime"])
        rec["runtime_select"] = out.strip()[-200:]
    lmsb.unload_all()
    rec["mem_antes"] = lmsb.gpu_mem_gb()
    try:
        model, t = lmsb.load(cfg["modelo"], cfg["carga"])
    except Exception as e:
        rec["error_carga"] = str(e)[:500]
        print("   ERROR de carga:", rec["error_carga"][:200], flush=True)
        lmsb.save_jsonl(os.path.join(RES, f"{fase}.jsonl"), rec)
        lmsb.unload_all()
        return
    rec["carga_s"] = t
    time.sleep(2)
    rec["mem_cargado"] = lmsb.gpu_mem_gb()
    print("   cargado en", t, "s", rec["mem_cargado"], flush=True)
    sm = SAMPLING[rec["muestreo"]]
    pred, raw_pred, api = sm["sdk"], sm.get("raw", {}), sm["api"]
    try:
        if cfg.get("velocidad"):
            rec["velocidad"] = speed_tests(model, cfg["velocidad"], cfg.get("gen_tokens", 256), pred, raw_pred)
        if cfg.get("aguja"):
            rec["aguja"] = [needle_test(model, n, pred, raw_pred) for n in cfg["aguja"]]
        rec["mem_tras_pruebas"] = lmsb.gpu_mem_gb()
        if cfg.get("tareas"):
            rec["tareas"] = []
            for rep in range(cfg.get("repeticiones", 1)):
                if cfg.get("suite") == "dificil":
                    res = task_suite_dificil("bench", api, cfg.get("max_tokens_tareas", 12288))
                else:
                    res = task_suite(model, "bench", pred, raw_pred, api, cfg.get("max_tokens_tareas", 8192))
                for x in res:
                    x["rep"] = rep + 1
                rec["tareas"] += res
            rec["nota_media"] = round(sum(x["nota"] for x in rec["tareas"]) / len(rec["tareas"]), 3)
            print("   NOTA MEDIA", rec["nota_media"], flush=True)
    except Exception as e:
        rec["error"] = traceback.format_exc()[-800:]
        print("   ERROR:", str(e)[:300], flush=True)
    lmsb.save_jsonl(os.path.join(RES, f"{fase}.jsonl"), rec)
    lmsb.unload_all()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fase")
    ap.add_argument("--solo", default="")
    ap.add_argument("--url", default="", help="modo cliente: URL OpenAI, p. ej. http://127.0.0.1:8080/v1 (spec 011)")
    ap.add_argument("--res", default="", help="carpeta de resultados (por defecto la de la spec 010)")
    ap.add_argument("--modelo", default="", help="modo cliente: id del modelo (si no, el primero de /v1/models)")
    a = ap.parse_args()
    solo = set(filter(None, a.solo.split(",")))
    if a.url:
        import cliente
        cliente.set_base(a.url)
    for cfg in FASES[a.fase]:
        if solo and cfg["nombre"] not in solo:
            continue
        if a.url:
            run_config_cliente(a.fase, {**cfg, **({"modelo": a.modelo} if a.modelo else {})}, a.res or RES)
        else:
            run_config(a.fase, cfg)
    print("\nFIN", a.fase, lmsb.now(), flush=True)
