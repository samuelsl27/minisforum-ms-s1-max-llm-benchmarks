"""Modo cliente del banco (spec 011): habla con cualquier servidor compatible con OpenAI por URL
(gufo en 127.0.0.1:8080/v1, LM Studio en 127.0.0.1:1234/v1...) sin cargar ni descargar modelos.

Mide por HTTP con streaming, igual para todos los motores:
  ttft_s  = segundos hasta el primer token (de razonamiento o de respuesta)
  pp_tps  = tokens del prompt / ttft_s
  tg_tps  = tokens generados (incluye razonamiento) / (wall_s - ttft_s)
Si el servidor manda `timings` al estilo llama.cpp, se guardan aparte en `timings_servidor`.
"""
from __future__ import annotations
import json, time
import requests

BASE = "http://127.0.0.1:8080/v1"

def set_base(url: str):
    global BASE
    BASE = url.rstrip("/")

def modelos() -> list[str]:
    r = requests.get(BASE + "/models", timeout=30)
    r.raise_for_status()
    return [m["id"] for m in r.json().get("data", [])]

def chat_stream(model_id: str, messages: list[dict], sampling: dict, max_tokens: int, timeout=3600) -> dict:
    body = {"model": model_id, "messages": messages, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, **sampling}
    t0 = time.time()
    t_first = None
    content, reasoning, n_chunks_tok = [], [], 0
    usage, timings, finish = {}, None, None
    with requests.post(BASE + "/chat/completions", json=body, stream=True, timeout=timeout) as r:
        if r.status_code >= 400:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        for raw in r.iter_lines(decode_unicode=False):
            if not raw or not raw.startswith(b"data:"):
                continue
            data = raw[5:].strip()
            if data == b"[DONE]":
                break
            j = json.loads(data)
            if j.get("usage"):
                usage = j["usage"]
            if j.get("timings"):
                timings = j["timings"]
            for ch in j.get("choices") or []:
                d = ch.get("delta") or {}
                rc = d.get("reasoning_content") or d.get("reasoning") or ""
                c = d.get("content") or ""
                if (rc or c or d.get("tool_calls")) and t_first is None:
                    t_first = time.time()
                if rc or c:
                    n_chunks_tok += 1
                reasoning.append(rc)
                content.append(c)
                if ch.get("finish_reason"):
                    finish = ch["finish_reason"]
    t1 = time.time()
    wall = t1 - t0
    ttft = (t_first or t1) - t0
    pt = usage.get("prompt_tokens")
    ct = usage.get("completion_tokens") or n_chunks_tok
    out = {
        "content": "".join(content).strip(),
        "reasoning_chars": len("".join(reasoning)),
        "wall_s": round(wall, 2),
        "ttft_s": round(ttft, 3),
        "prompt_tokens": pt,
        "predicted_tokens": ct,
        "stop_reason": finish,
        "tg_tps": round(ct / (wall - ttft), 2) if ct and wall > ttft else None,
    }
    if pt and ttft:
        out["pp_tps"] = round(pt / ttft, 1)
    ptd = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    if ptd is not None:
        out["cached_tokens"] = ptd
    if timings:
        out["timings_servidor"] = timings
    return out
