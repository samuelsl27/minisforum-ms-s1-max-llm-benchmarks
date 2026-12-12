"""Repite una petición de una sesión de Hermes que acabó en bucle y mide el razonamiento (spec 012, §6 del informe).

Reconstruye la petición desde `hermes sessions export --session-id <id> f7_gufo.jsonl` (prompt de sistema, herramientas,
mensajes y razonamiento anterior) y la lanza N veces en paralelo. Corta la respuesta con el detector de bucles de Hermes
(repetition_guard_hermes.py, copia de agent/repetition_guard.py).

python bucle.py --url http://127.0.0.1:8080/v1 --modelo Qwen4-35B-A3B --hasta 33 --n 4 --nombre gufo_base
  --hasta N               usa los mensajes [0, N): 33 = la llamada 17 (la del bucle); 3 = la llamada 2 (64K de razonamiento)
  --extra '{"reasoning_budget_tokens": 8192}'   campos añadidos a la petición
  --sin-razonamiento      quita el razonamiento de los turnos anteriores
"""
from __future__ import annotations
import argparse, concurrent.futures as cf, json, pathlib, time

import requests
from repetition_guard_hermes import is_runaway_repetition

SES = pathlib.Path(r"C:\IA_Pruebas\spec012\bucle\f7_gufo.jsonl")
RES = pathlib.Path(__file__).resolve().parent.parent / "results" / "agent-tasks" / "bucle"
COLA = 64_000      # caracteres finales que mira el detector, como Hermes en streaming
PASO = 8_000


def peticion(hasta: int, sin_razonamiento: bool) -> tuple[list, list]:
    d = json.loads(SES.read_text(encoding="utf-8").splitlines()[0])
    tools = json.loads(d["tool_names"])["tools"]
    msgs = [{"role": "system", "content": d["system_prompt"]}]
    for m in d["messages"][:hasta]:
        x = {"role": m["role"], "content": m.get("content") or ""}
        if m["role"] == "assistant":
            if not sin_razonamiento and m.get("reasoning_content"):
                x["reasoning_content"] = m["reasoning_content"]
            if m.get("tool_calls"):
                x["tool_calls"] = [{"id": c["id"], "type": "function", "function": c["function"]} for c in m["tool_calls"]]
        if m["role"] == "tool":
            x["tool_call_id"] = m["tool_call_id"]
        msgs.append(x)
    return msgs, tools


def una(a, i: int, msgs, tools) -> dict:
    body = {"model": a.modelo, "messages": msgs, "tools": tools, "stream": True, "stream_options": {"include_usage": True},
            "reasoning_effort": a.esfuerzo, "max_tokens": a.max_tokens, **json.loads(a.extra)}
    t0 = time.time(); razon, cont, herr = "", "", []
    usage, fin, bucle, prox, t1 = {}, None, False, 16_000, None
    try:
        with requests.post(a.url.rstrip("/") + "/chat/completions", json=body, stream=True, timeout=7200) as r:
            if r.status_code >= 400:
                return {"i": i, "error": f"HTTP {r.status_code}: {r.text[:400]}"}
            for raw in r.iter_lines():
                if not raw.startswith(b"data:") or raw.strip() == b"data: [DONE]":
                    continue
                j = json.loads(raw[5:]); usage = j.get("usage") or usage
                for ch in j.get("choices") or []:
                    d = ch.get("delta") or {}
                    razon += d.get("reasoning_content") or d.get("reasoning") or ""
                    cont += d.get("content") or ""
                    if d or t1:
                        t1 = t1 or time.time()
                    for c in d.get("tool_calls") or []:
                        n = (c.get("function") or {}).get("name")
                        if n:
                            herr.append(n)
                    fin = ch.get("finish_reason") or fin
                if len(razon) >= prox:
                    prox = len(razon) + PASO
                    if is_runaway_repetition(razon[-COLA:]):
                        bucle, fin = True, "bucle"
                        break
    except Exception as e:
        return {"i": i, "error": repr(e)[:400], "razon_chars": len(razon), "cola": razon[-600:]}
    return {"i": i, "fin": fin, "bucle": bucle, "razon_chars": len(razon), "contenido_chars": len(cont), "herramientas": herr,
            "prompt_tokens": usage.get("prompt_tokens"), "tokens_salida": usage.get("completion_tokens"),
            "ttft_s": round((t1 or t0) - t0, 1), "s": round(time.time() - t0, 1), "contenido": cont[:1500], "cola": razon[-1200:]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True); ap.add_argument("--modelo", required=True); ap.add_argument("--nombre", required=True)
    ap.add_argument("--hasta", type=int, default=33); ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--paralelo", type=int, default=4); ap.add_argument("--max-tokens", type=int, default=45000)
    ap.add_argument("--extra", default="{}"); ap.add_argument("--esfuerzo", default="low")
    ap.add_argument("--sin-razonamiento", action="store_true")
    a = ap.parse_args()
    msgs, tools = peticion(a.hasta, a.sin_razonamiento)
    RES.mkdir(parents=True, exist_ok=True)
    cab = {k: v for k, v in vars(a).items()}
    print(f"[{time.strftime('%H:%M:%S')}] {a.nombre} hasta={a.hasta} n={a.n} extra={a.extra} sin_razonamiento={a.sin_razonamiento}", flush=True)
    with cf.ThreadPoolExecutor(a.paralelo) as ex:
        for f in cf.as_completed([ex.submit(una, a, i, msgs, tools) for i in range(a.n)]):
            r = f.result()
            with open(RES / "bucle.jsonl", "a", encoding="utf-8") as fo:
                fo.write(json.dumps({"fecha": time.strftime("%Y-%m-%d %H:%M:%S"), **cab, **r}, ensure_ascii=False) + "\n")
            print("   ", {k: r.get(k) for k in ("i", "fin", "razon_chars", "contenido_chars", "herramientas", "prompt_tokens", "tokens_salida", "ttft_s", "s", "error") if r.get(k) is not None}, flush=True)
    print(f"FIN {a.nombre} {time.strftime('%H:%M:%S')}", flush=True)
