"""Juez a ciegas de la spec 012.

python juez.py preparar gufo_p1,gufo_p2,lmstudio_p1,lmstudio_p2
    -> resultados/juez/paquetes/<tarea>.md (respuestas barajadas con etiquetas R1..Rn, sin motor ni rutas)
       resultados/juez/mapa_secreto.json (etiqueta -> ejecución; NO se da al juez)
python juez.py combinar
    -> lee resultados/juez/notas_juez.json ({tarea: {etiqueta: {"nota": 0-10, "motivo": "..."}}}),
       desvela, combina con la nota automática y escribe resultados/tablas.md y notas_finales.json
"""
from __future__ import annotations
import json, os, pathlib, random, re, shutil, statistics, sys

RES = pathlib.Path(__file__).resolve().parent.parent / "results" / "agent-tasks"
TANDA = os.environ.get("TANDA", "")  # p. ej. TANDA=_p2: carpetas juez_p2 y juez_nivel2_p2; combinar une todas las tandas
J = RES / f"juez{TANDA}"
sys.path.insert(0, str(pathlib.Path(__file__).parent))


def _limpiar(texto: str, ejecuciones: list[str]) -> str:
    t = texto or ""
    for e in ejecuciones:
        t = t.replace(e, "<ejecucion>")
    t = re.sub(r"(?i)(gufo|lm ?studio|lmstudio|qwen/qwen4-35b-a3b|Qwen4-35B-A3B|127\.0\.0\.1:(8080|1234))", "<oculto>", t)
    return t


def _resumen_llamadas(reg: dict, ejec: list[str]) -> str:
    out = []
    for c in reg.get("llamadas", [])[:60]:
        a = json.dumps(c.get("args"), ensure_ascii=False)
        a = a if len(a) < 400 else a[:400] + "…"
        r = (c.get("resultado") or "").replace("\n", " ")
        r = r if len(r) < 300 else r[:300] + "…"
        estado = "BLOQUEADA: " + c["bloqueada"] if c.get("bloqueada") else ("ok" if c.get("ok") else "error")
        out.append(f"- t{c['turno']} `{c['nombre']}` {a} → [{estado}] {r}")
    if len(reg.get("llamadas", [])) > 60:
        out.append(f"- … y {len(reg['llamadas']) - 60} llamadas más")
    return _limpiar("\n".join(out) or "(ninguna)", ejec)


def _tandas(base: str):
    """(notas del juez, id, etiqueta -> ejecución) de todas las tandas: juez, juez_p2..."""
    for d in sorted(p for p in RES.glob(base + "*") if re.fullmatch(base + r"(_p\d+)?", p.name) and (p / "notas_juez.json").exists()):
        mapa = json.loads((d / "mapa_secreto.json").read_text(encoding="utf-8")); notas = json.loads((d / "notas_juez.json").read_text(encoding="utf-8"))
        for k, v in mapa.items():
            yield notas, k, v


def preparar(ejecuciones: list[str], semilla=2026):
    from tareas_agente import POR_ID
    if J.exists():
        shutil.rmtree(J / "paquetes", ignore_errors=True)
    (J / "paquetes").mkdir(parents=True, exist_ok=True)
    rnd = random.Random(semilla)
    mapa = {}
    for tid, t in POR_ID.items():
        regs = []
        for e in ejecuciones:
            f = RES / e / f"{tid}.json"
            if f.exists():
                r = json.loads(f.read_text(encoding="utf-8"))
                if r.get("estado") == "ok":
                    regs.append((e, r))
        if not regs:
            continue
        rnd.shuffle(regs)
        mapa[tid] = {}
        enun = t.enunciado if len(t.enunciado) < 6000 else t.enunciado[:6000] + "\n[… el resto del mensaje era el texto completo de la norma o del informe]"
        md = [f"# Tarea {tid} — {t.titulo}\n", "## Enunciado que recibió el asistente\n", enun.replace("{trabajo}", "<carpeta de trabajo>"),
              "\n## Rúbrica (puntúa de 0 a 10)\n", t.rubrica,
              "\nCriterios generales: corrección técnica, que no invente datos ni artículos, que haga lo pedido con las herramientas, "
              "claridad y utilidad de la respuesta final. Las comprobaciones automáticas ya puntúan aparte lo verificable; úsalas como hechos, "
              "pero tu nota es sobre la calidad global del trabajo y de la respuesta.\n"]
        for i, (e, r) in enumerate(regs, start=1):
            et = f"R{i}"
            mapa[tid][et] = e
            imgs = []
            for p0 in (r.get("imagen_para_juez"), r.get("vista_bricscad")):
                if not p0:
                    continue
                src = pathlib.Path(p0)
                if not src.exists():  # las carpetas del nivel 1 se archivaron fuera de C:\IA_Pruebas
                    src = pathlib.Path(str(p0).replace(r"C:\IA_Pruebas\spec012\trabajo", str(RES / "trabajo_archivado" / "nivel1" / "trabajo")))
                if src.exists():
                    (J / "imagenes").mkdir(parents=True, exist_ok=True)
                    dst = J / "imagenes" / f"{tid}_{et}{src.suffix}"
                    shutil.copy(src, dst); imgs.append(str(dst))
            md += [f"\n---\n## Respuesta {et}\n",
                   f"Fin: {r.get('fin')} · {r.get('n_llamadas')} llamadas a herramientas · {r.get('bloqueos')} bloqueos · {r.get('tokens_salida')} tokens generados\n",
                   "### Comprobaciones automáticas\n" + "\n".join(f"- {d}" for d in r.get("detalle_auto") or []) + f"\nNota automática: {r.get('nota_auto')}\n",
                   "### Imágenes del resultado\n" + ("\n".join(f"- {p}" for p in imgs) if imgs else "(ninguna)") + "\n",
                   "### Llamadas a herramientas\n" + _resumen_llamadas(r, ejecuciones) + "\n",
                   "### Respuesta final\n" + (_limpiar(r.get("respuesta"), ejecuciones) or "(vacía)") + "\n"]
        (J / "paquetes" / f"{tid}.md").write_text("\n".join(md), encoding="utf-8")
    (J / "mapa_secreto.json").write_text(json.dumps(mapa, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(mapa)} paquetes en {J / 'paquetes'}")


def combinar():
    from tareas_agente import POR_ID
    filas = []; mapa = {}
    for notas, tid, et2e in _tandas("juez"):
        t = POR_ID[tid]; mapa[tid] = 1
        for et, e in et2e.items():
            r = json.loads((RES / e / f"{tid}.json").read_text(encoding="utf-8"))
            nj = (notas.get(tid, {}).get(et) or {}).get("nota")
            auto = r.get("nota_auto")
            if auto is None and nj is not None:
                final = nj / 10
            elif nj is None:
                final = auto
            else:
                final = t.peso_auto * auto + (1 - t.peso_auto) * nj / 10
            motor, pasada = e.rsplit("_p", 1)
            filas.append({"tarea": tid, "bloque": t.bloque, "motor": motor, "pasada": int(pasada), "auto": auto, "juez": nj,
                          "final": round(final, 4) if final is not None else None, "segundos": r.get("segundos"),
                          "llamadas": r.get("n_llamadas"), "tokens_salida": r.get("tokens_salida"), "fin": r.get("fin"),
                          "motivo_juez": (notas.get(tid, {}).get(et) or {}).get("motivo")})
    (RES / "notas_finales.json").write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    motores = sorted({f["motor"] for f in filas})
    md = ["# Spec 012 — tablas generadas por juez.py combinar\n"]
    md.append("## Nota final por bloque (media de tareas y pasadas)\n")
    md.append("| Bloque | " + " | ".join(motores) + " |"); md.append("|---" * (len(motores) + 1) + "|")
    for b in "ABCDE":
        cel = []
        for m in motores:
            v = [f["final"] for f in filas if f["bloque"] == b and f["motor"] == m and f["final"] is not None]
            cel.append(f"{statistics.mean(v):.2f}" if v else "—")
        md.append(f"| {b} | " + " | ".join(cel) + " |")
    tot = []
    for m in motores:
        v = [f["final"] for f in filas if f["motor"] == m and f["final"] is not None]
        tot.append(f"**{statistics.mean(v):.2f}**" if v else "—")
    md.append("| **Total** | " + " | ".join(tot) + " |\n")
    md.append("## Por tarea (final = auto ponderada + juez; entre paréntesis cada pasada)\n")
    md.append("| Tarea | " + " | ".join(f"{m} final | {m} auto | {m} juez | {m} min" for m in motores) + " |")
    md.append("|---" * (1 + 4 * len(motores)) + "|")
    for tid in mapa:
        cel = []
        for m in motores:
            fs = sorted([f for f in filas if f["tarea"] == tid and f["motor"] == m], key=lambda f: f["pasada"])
            fin = [f["final"] for f in fs if f["final"] is not None]
            au = [f["auto"] for f in fs if f["auto"] is not None]
            ju = [f["juez"] for f in fs if f["juez"] is not None]
            seg = [f["segundos"] for f in fs if f["segundos"]]
            fmt = lambda xs, d=2: (f"{statistics.mean(xs):.{d}f} (" + " · ".join(f"{x:.{d}f}" for x in xs) + ")") if xs else "—"
            cel += [fmt(fin), fmt(au), fmt(ju, 1), f"{statistics.mean(seg) / 60:.1f}" if seg else "—"]
        md.append(f"| {tid} | " + " | ".join(cel) + " |")
    (RES / "tablas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:14]))


if __name__ == "__main__":
    if sys.argv[1] == "preparar":
        preparar(sys.argv[2].split(","))
    elif sys.argv[1] == "combinar":
        combinar()


# ============================================================================ nivel 2 (encargos por Hermes)
J2 = RES / f"juez_nivel2{TANDA}"


def preparar_n2(ejecuciones: list[str], semilla=2027):
    from nivel2_encargos import POR_ID as P2, texto_entregas
    shutil.rmtree(J2 / "paquetes", ignore_errors=True); (J2 / "paquetes").mkdir(parents=True, exist_ok=True)
    rnd = random.Random(semilla); mapa = {}
    for eid, e in P2.items():
        regs = []
        for ej in ejecuciones:
            f = RES / "nivel2" / ej / f"{eid}.json"
            if f.exists():
                r = json.loads(f.read_text(encoding="utf-8"))
                if r.get("estado") == "ok":
                    regs.append((ej, r))
        if not regs:
            continue
        rnd.shuffle(regs); mapa[eid] = {}
        md = [f"# Encargo {eid} — {e.titulo}\n", "## Encargo que recibió el asistente (Hermes)\n", e.texto.replace("{d}", "<carpeta de trabajo>"),
              "\n## Rúbrica (puntúa de 0 a 10)\n", e.rubrica,
              "\nCriterios generales: que el encargo quede hecho y entregado, corrección técnica, que no invente datos ni artículos, "
              "que avise de problemas y supuestos, calidad profesional de lo entregado y de la respuesta final. Un encargo a medias o sin "
              "respuesta final pierde nota aunque el análisis sea bueno. Las comprobaciones automáticas son hechos verificados.\n"]
        for i, (ej, r) in enumerate(regs, start=1):
            et = f"R{i}"; mapa[eid][et] = ej
            w = pathlib.Path(r.get("archivado_en", ""))
            ent = texto_entregas(w) if w.exists() else ""
            llam = r.get("llamadas") or []
            resumen_ll = "\n".join(f"- `{c.get('nombre')}` {json.dumps(c.get('input'), ensure_ascii=False)[:250]}" for c in llam[:40])
            if len(llam) > 40:
                resumen_ll += f"\n- … y {len(llam) - 40} llamadas más"
            md += [f"\n---\n## Respuesta {et}\n",
                   f"Código de salida de Hermes: {r.get('rc')} · {len(llam)} llamadas · {(r.get('tokens') or {}).get('output')} tokens generados · "
                   f"{round((r.get('segundos_reloj') or 0) / 60, 1)} min\n",
                   "### Comprobaciones automáticas\n" + "\n".join(f"- {d}" for d in r.get("detalle_auto") or []) + f"\nNota automática: {r.get('nota_auto')}\n",
                   "### Ficheros entregados\n" + ("\n".join(f"- {x}" for x in r.get("entregados") or []) or "(ninguno)") + "\n",
                   "### Texto de lo entregado (docx, md, txt y csv; recortado)\n" + (_limpiar(ent[:12000], ejecuciones) or "(nada)") + "\n",
                   "### Llamadas a herramientas (primeras 40)\n" + _limpiar(resumen_ll, ejecuciones) + "\n",
                   "### Respuesta final de Hermes\n" + (_limpiar(r.get("respuesta"), ejecuciones)[:8000] or "(vacía)") + "\n"]
        (J2 / "paquetes" / f"{eid}.md").write_text("\n".join(md), encoding="utf-8")
    (J2 / "mapa_secreto.json").write_text(json.dumps(mapa, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(mapa)} paquetes en {J2 / 'paquetes'}")


def combinar_n2():
    from nivel2_encargos import POR_ID as P2
    filas = []; mapa = {}
    for notas, eid, et2e in _tandas("juez_nivel2"):
        e = P2[eid]; mapa[eid] = 1
        for et, ej in et2e.items():
            r = json.loads((RES / "nivel2" / ej / f"{eid}.json").read_text(encoding="utf-8"))
            nj = (notas.get(eid, {}).get(et) or {}).get("nota"); auto = r.get("nota_auto")
            final = auto if nj is None else (nj / 10 if auto is None else e.peso_auto * auto + (1 - e.peso_auto) * nj / 10)
            motor, pasada = ej.rsplit("_p", 1)
            filas.append({"encargo": eid, "motor": motor, "pasada": int(pasada), "auto": auto, "juez": nj, "final": round(final, 4),
                          "minutos": round((r.get("segundos_reloj") or 0) / 60, 1), "llamadas": len(r.get("llamadas") or []),
                          "rc": r.get("rc"), "motivo_juez": (notas.get(eid, {}).get(et) or {}).get("motivo")})
    (RES / "notas_finales_nivel2.json").write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    motores = sorted({f["motor"] for f in filas})
    md = ["# Spec 012 — nivel 2 (encargos por Hermes): tablas de juez.py combinar_n2\n",
          "| Encargo | " + " | ".join(f"{m} final | {m} auto | {m} juez | {m} min" for m in motores) + " |", "|---" * (1 + 4 * len(motores)) + "|"]
    for eid in mapa:
        cel = []
        for m in motores:
            fs = [f for f in filas if f["encargo"] == eid and f["motor"] == m]
            fs.sort(key=lambda f: f["pasada"])
            if fs:
                def c(k, d):
                    v = [f[k] for f in fs if f[k] is not None]
                    return (f"{statistics.mean(v):.{d}f}" + (" (" + " · ".join(f"{x:.{d}f}" for x in v) + ")" if len(v) > 1 else "")) if v else "—"
                cel += [c("final", 2), c("auto", 2), c("juez", 1), c("minutos", 1)]
            else:
                cel += ["—"] * 4
        md.append(f"| {eid} | " + " | ".join(cel) + " |")
    tot = []
    for m in motores:
        ps = sorted({f["pasada"] for f in filas if f["motor"] == m}); x = {p: [f for f in filas if f["motor"] == m and f["pasada"] == p and f["encargo"] != "F1P"] for p in ps}
        tot += [f"**{statistics.mean(statistics.mean(f['final'] for f in x[p]) for p in ps if x[p]):.2f}** (" + " · ".join(f"{statistics.mean(f['final'] for f in x[p]):.2f}" for p in ps if x[p]) + ")",
                "", "", " · ".join(f"{sum(f['minutos'] for f in x[p]):.0f}" for p in ps if x[p])]
    md.append("| **Media / minutos por pasada (sin F1P)** | " + " | ".join(tot) + " |")
    (RES / "tablas_nivel2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__" and sys.argv[1] in ("preparar_n2", "combinar_n2"):
    preparar_n2(sys.argv[2].split(",")) if sys.argv[1] == "preparar_n2" else combinar_n2()
