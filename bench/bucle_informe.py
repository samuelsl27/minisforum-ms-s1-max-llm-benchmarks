"""Resume resultados/bucle/bucle.jsonl: por configuración, bucles, tokens, tiempo y en qué acabó cada repetición."""
import collections, json, pathlib, statistics as st
R = pathlib.Path(__file__).resolve().parent.parent / "results" / "agent-tasks" / "bucle" / "bucle.jsonl"
g = collections.OrderedDict()
for l in R.read_text(encoding="utf-8").splitlines():
    r = json.loads(l)
    if not r["nombre"].startswith("validacion"):
        g.setdefault((r["nombre"], r["hasta"]), []).append(r)
print("| Configuración | Petición | n | Bucles | Sin acabar | Actúa o responde | Tokens de salida (mediana; todos) | Min (mediana) |\n|---|---|---|---|---|---|---|---|")
for (n, h), rs in g.items():
    ok = [r for r in rs if not r.get("error")]
    tk = [r["tokens_salida"] or round(r["razon_chars"] / 3.4) for r in ok]
    util = sum(r["fin"] in ("tool_calls", "stop") and bool(r["herramientas"] or r["contenido_chars"]) for r in ok)
    print(f"| {n} | llamada {'17' if h == 33 else '2'} | {len(rs)} | {sum(bool(r.get('bucle')) for r in ok)} | {sum(r['fin'] == 'length' for r in ok)} | {util} | "
          f"{st.median(tk):.0f} ({', '.join(map(str, sorted(tk)))}) | {st.median([r['s'] for r in ok]) / 60:.1f} |" + (f" errores={len(rs) - len(ok)}" if len(ok) < len(rs) else ""))
