"""Genera tablas Markdown a partir de resultados\\*.jsonl (spec 010).
Uso: python informe.py  -> escribe resultados\\tablas.md
"""
import json, os, glob, collections

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "lmstudio-qwen4")

def load(fase):
    p = os.path.join(RES, f"{fase}.jsonl")
    if not os.path.exists(p):
        return []
    recs = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    # si una configuración se repitió, vale la última
    last = collections.OrderedDict()
    for r in recs:
        last[r["nombre"]] = r
    return list(last.values())

def f(x, d=1):
    return "—" if x is None else (f"{x:.{d}f}".replace(".", ",") if isinstance(x, (int, float)) else str(x))

def speed_cols(r, sizes):
    v = {s["objetivo_tokens"]: s for s in r.get("velocidad", [])}
    cols = []
    for n in sizes:
        s = v.get(n, {})
        cols.append(f"{f(s.get('pp_tps'), 0)} / {f(s.get('tg_tps'))}" if s and not s.get("error") else ("error" if s else "—"))
    return cols

def mem(r, k="mem_cargado"):
    m = r.get(k) or {}
    return f(m.get("proc_gpu_dedicada_gb")), f(m.get("ram_libre_gb"))

def tabla_velocidad(fase, sizes, extra=None):
    rs = load(fase)
    if not rs:
        return ""
    hdr = ["Configuración", "Carga (s)", "GPU proceso (GB)", "RAM libre (GB)"] + [f"pp / tg @{n // 1024 if n >= 1024 else n}{'K' if n >= 1024 else ''}" for n in sizes]
    if extra:
        hdr += [e[0] for e in extra]
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for r in rs:
        if r.get("error_carga"):
            out.append(f"| {r['nombre']} | NO CARGA: {r['error_carga'][:90]} |" + " |" * (len(hdr) - 2))
            continue
        g, ram = mem(r)
        row = [r["nombre"], f(r.get("carga_s")), g, ram] + speed_cols(r, sizes)
        if extra:
            row += [e[1](r) for e in extra]
        out.append("| " + " | ".join(row) + " |")
    return "\n".join(out)

def mtp_rate(r):
    a = t = 0
    for s in r.get("velocidad", []):
        a += s.get("accepted_draft_tokens_count") or 0
        t += s.get("total_draft_tokens_count") or 0
    return f"{100 * a / t:.0f} %" if t else "—"

def aguja(r):
    a = r.get("aguja") or []
    return "; ".join(f"{x.get('prompt_tokens') or x.get('objetivo_tokens')} tok → {f(x.get('aciertos', 0) * 3, 0)}/3 ({f(x.get('pp_tps'), 0)} pp)" for x in a) or "—"

def tabla_tareas(fase):
    rs = [r for r in load(fase) if r.get("tareas")]
    if not rs:
        return ""
    cats = []
    for r in rs:
        for t in r["tareas"]:
            if t["categoria"] not in cats:
                cats.append(t["categoria"])
    hdr = ["Configuración", "Repeticiones", "Nota media"] + cats + ["Tiempo por repetición (min)", "Tokens por repetición", "tok/s aprox."]
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for r in rs:
        by = collections.defaultdict(list)
        for t in r["tareas"]:
            by[t["categoria"]].append(t["nota"])
        reps = max(t.get("rep", 1) for t in r["tareas"])
        tt = sum(t.get("wall_s") or 0 for t in r["tareas"])
        tok = sum(t.get("predicted_tokens") or 0 for t in r["tareas"])
        row = [r["nombre"], str(reps), f(r.get("nota_media"), 2)] + [f(sum(by[c]) / len(by[c]), 2) if by[c] else "—" for c in cats]
        row += [f(tt / 60 / reps), str(tok // reps), f(tok / tt if tt else None)]
        out.append("| " + " | ".join(row) + " |")
    det = ["", "Detalle por tarea (nota):", "", "| Tarea | " + " | ".join(r["nombre"] for r in rs) + " |", "|---|" + "---|" * len(rs)]
    tids = list(dict.fromkeys(t["tarea"] for r in rs for t in r["tareas"]))
    for tid in tids:
        cells = []
        for r in rs:
            v = [x["nota"] for x in r["tareas"] if x["tarea"] == tid]
            cells.append(f(sum(v) / len(v), 2) if v else "—")
        det.append(f"| {tid} | " + " | ".join(cells) + " |")
    return "\n".join(out + det)

if __name__ == "__main__":
    S = [512, 4096, 16384, 32768]
    parts = ["# Tablas generadas por `informe.py`", "",
             "pp = lectura del prompt (tok/s); tg = generación (tok/s); GPU proceso = memoria dedicada del proceso de LM Studio tras cargar.", ""]
    for fase, sizes, extra in [("f1_runtime", S, None), ("f2_carga", [512, 16384], [("MTP aceptados", mtp_rate)]),
                               ("f3_contexto", [512, 16384], [("Aguja", aguja)]), ("f4_modelos", [512, 16384], None),
                               ("f10_final", S, [("Aguja", aguja)])]:
        t = tabla_velocidad(fase, sizes, extra)
        if t:
            parts += [f"## {fase}", "", t, ""]
    for fase in ("f4_modelos", "f5_muestreo", "f6_dificil", "f6b_lentos", "f7_esfuerzo", "f8_q4_q8", "f9_q8_esfuerzo"):
        t = tabla_tareas(fase)
        if t:
            parts += [f"## {fase} — tareas", "", t, ""]
    open(os.path.join(RES, "tablas.md"), "w", encoding="utf-8").write("\n".join(parts))
    print("\n".join(parts))
