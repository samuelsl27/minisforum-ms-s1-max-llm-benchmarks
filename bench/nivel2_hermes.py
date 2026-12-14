"""Nivel 2 de la spec 012: lanza los encargos con el CLI de Hermes contra gufo o LM Studio y los puntúa.

python nivel2_hermes.py --motor gufo|lmstudio --pasada 1 [--solo F1,F3]
Resultados: specs/012-.../resultados/nivel2/<motor>_p<pasada>/<F#>.json (+ hermes.jsonl en la carpeta de trabajo)
"""
from __future__ import annotations
import argparse, asyncio, json, os, pathlib, shutil, subprocess, time, traceback

from agente import PoolMCP
from tareas_agente import limpiar
from nivel2_encargos import ENCARGOS, N2, DATOS

RES = pathlib.Path(__file__).resolve().parent.parent / "results" / "agent-tasks" / "nivel2"
ARCHIVO = pathlib.Path(__file__).resolve().parent.parent / "results" / "agent-tasks" / "trabajo_archivado" / "nivel2"
PROVEEDOR = {"gufo": ("gufo", "Qwen4-35B-A3B"), "lmstudio": ("lmstudio", "qwen/qwen4-35b-a3b")}
TOOLSETS = "web,terminal,file,code_execution,vision,todo,delegation,skills,qgis,bricscad,word,vectorcraft,pdfcraft"
TOOLSETS_SIN_APPS = "web,terminal,file,code_execution,vision,todo,delegation,skills"  # --sin-apps: no toca QGIS ni BricsCAD del usuario
SIN_APPS = False
HERMES = shutil.which("hermes") or os.path.expandvars(r"%LOCALAPPDATA%\hermes\bin\hermes.exe")


def leer_eventos(ruta: pathlib.Path) -> dict:
    llam, por_id, textos, final = [], {}, [], {}
    for l in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(l)
        except Exception:
            continue
        t = d.get("type")
        if t == "tool_use":
            c = {"nombre": d.get("name"), "input": d.get("input"), "output": None, "t": d.get("timestamp")}
            llam.append(c); por_id[d.get("tool_call_id")] = c
        elif t == "tool_result":
            c = por_id.get(d.get("tool_call_id"))
            if c is not None:
                o = d.get("output"); c["output"] = (o if isinstance(o, str) else json.dumps(o, ensure_ascii=False))[:8000]
        elif t == "text":
            textos.append(d.get("text") or "")
        elif t == "result":
            final = d
    return {"llamadas": llam, "respuesta": final.get("text") or "".join(textos), "tokens": final.get("tokens"),
            "duracion_s": round((final.get("duration_ms") or 0) / 1000, 1), "exit_code": final.get("exit_code"),
            "error": final.get("error"), "sesion": final.get("session_id")}


GUFO_BAT = str(pathlib.Path(__file__).resolve().parent.parent / "gufo" / "gufo-server.bat")


def gufo_listo(espera=180) -> bool:
    import urllib.request
    t = time.time()
    while time.time() - t < espera:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=5) as r:
                if b'"data"' in r.read():
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False


def arrancar_gufo():
    if gufo_listo(3):
        return
    subprocess.Popen(["cmd.exe", "/c", GUFO_BAT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
    if not gufo_listo(240):
        raise RuntimeError("gufo no arranca")


async def cortar_motor(motor: str):
    """Tras un tiempo agotado, el agente de Hermes sigue en el gateway: se le quita el servidor un minuto
    para que agote sus reintentos y abandone; después se vuelve a arrancar."""
    if motor == "lmstudio":
        subprocess.run(["lms", "server", "stop"], capture_output=True)
        await asyncio.sleep(75)
        subprocess.run(["lms", "server", "start"], capture_output=True)
    else:
        subprocess.run(["taskkill", "/F", "/IM", "gufo.exe"], capture_output=True)
        await asyncio.sleep(75)
        await asyncio.to_thread(arrancar_gufo)


async def limpiar_apps(pool):
    """Suelta los ficheros que tengan abiertos QGIS y BricsCAD antes de mover la carpeta."""
    if SIN_APPS:
        return
    from tareas_agente import LISP_CERRAR
    for srv, h, a in [("qgis", "code", {"action": "execute", "params": {"code": "from qgis.core import QgsProject\nQgsProject.instance().clear()"}}),
                      ("bricscad", "manage_files", {"operations": "new"}),
                      ("bricscad", "execute_lisp", {"operations": json.dumps([{"action": "eval", "code": LISP_CERRAR}])})]:
        try:
            await pool.llamar(srv, h, a, privilegiado=True, timeout=60)
        except Exception:
            pass
    await asyncio.sleep(2)


async def correr(motor: str, pasada: int, solo: set[str]):
    prov, modelo = PROVEEDOR[motor]
    cres = RES / f"{motor}_p{pasada}"; cres.mkdir(parents=True, exist_ok=True)
    pool = PoolMCP()
    if motor == "gufo":
        await asyncio.to_thread(arrancar_gufo)
    try:
        for e in ENCARGOS:
            if (solo and e.id not in solo) or (e.partes and not solo):
                continue
            w = N2 / f"{motor}_p{pasada}" / e.id
            if SIN_APPS:
                if e.necesita:
                    raise SystemExit(f"{e.id} necesita {e.necesita}: no se puede lanzar con --sin-apps")
                shutil.rmtree(w, ignore_errors=True)
            else:
                await limpiar(pool, w)
            shutil.copytree(DATOS / e.carpeta_datos, w / "datos")
            (w / "entrega").mkdir(parents=True, exist_ok=True)
            reg = {"encargo": e.id, "titulo": e.titulo, "motor": motor, "pasada": pasada, "proveedor": prov, "modelo": modelo,
                   "fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "toolsets": TOOLSETS_SIN_APPS if SIN_APPS else TOOLSETS}
            print(f"[{time.strftime('%H:%M:%S')}] {motor} p{pasada} {e.id} {e.titulo}", flush=True)
            try:
                if e.preparar:
                    await e.preparar(w, pool)
                t0 = time.time(); evs = []
                for k, parte in enumerate(e.partes or (e.texto,)):
                    suf = f"_{k + 1}" if e.partes else ""
                    (w / f"encargo{suf}.txt").write_text(parte.replace("{d}", str(w)), encoding="utf-8")
                    cmd = [HERMES, "chat", "--query-file", str(w / f"encargo{suf}.txt"), "--provider", prov, "-m", modelo, "--reasoning", "low",
                           "--format", "stream-json", "--in", str(w), "--max-turns", "70", "-t", TOOLSETS_SIN_APPS if SIN_APPS else TOOLSETS]
                    if evs:
                        cmd += ["--resume", evs[-1]["sesion"]]
                    with open(w / f"hermes{suf}.jsonl", "w", encoding="utf-8") as fo, open(w / f"hermes{suf}.err", "w", encoding="utf-8") as fe:
                        try:
                            pr = await asyncio.to_thread(subprocess.run, cmd, stdout=fo, stderr=fe, cwd=str(w), timeout=10800)  # red de seguridad: Hermes termina por --max-turns; cortar deja agentes vivos en el gateway
                            rc = pr.returncode
                        except subprocess.TimeoutExpired:
                            rc = "timeout"
                            await cortar_motor(motor)  # el agente sigue vivo en el gateway de Hermes: hay que dejarlo sin modelo
                    evs.append(leer_eventos(w / f"hermes{suf}.jsonl"))
                    if e.partes:
                        print(f"    parte {k + 1}: rc={rc}  {len(evs[-1]['llamadas'])} llamadas  {time.time() - t0:.0f} s acumulados", flush=True)
                    if not evs[-1].get("sesion") or rc == "timeout":
                        break
                ev = evs[-1]
                if len(evs) > 1:
                    ev = {**ev, "llamadas": [c for x in evs for c in x["llamadas"]], "duracion_s": sum(x["duracion_s"] for x in evs),
                          "respuesta": "\n\n".join(f"[Respuesta al mensaje {i + 1}]\n{x['respuesta']}" for i, x in enumerate(evs)),
                          "tokens": evs[-1].get("tokens") or evs[-2].get("tokens")}  # con --resume, Hermes da los tokens acumulados de la sesión: no se suman
                ev["segundos_reloj"] = round(time.time() - t0, 1); ev["rc"] = rc
                nota, det = await e.comprobar(w, ev, pool) if e.comprobar else (None, [])
                entregados = sorted(str(p.relative_to(w / "entrega")) for p in (w / "entrega").rglob("*") if p.is_file())
                reg.update({"estado": "ok", "nota_auto": round(nota, 4) if nota is not None else None, "detalle_auto": det,
                            "peso_auto": e.peso_auto, "rubrica": e.rubrica, "entregados": entregados, **ev})
                tok = (ev.get("tokens") or {})
                print(f"    auto={None if nota is None else round(nota, 3)}  rc={rc}  {ev['segundos_reloj']} s  {len(ev['llamadas'])} llamadas  "
                      f"{tok.get('output')} tok salida  entregados={len(entregados)}  error={ev.get('error')}", flush=True)
                for d in det:
                    print("      " + d, flush=True)
            except Exception as ex:
                reg.update({"estado": "error_banco", "error": repr(ex), "traza": traceback.format_exc()[-3000:]})
                print(f"    ERROR DEL BANCO: {ex!r}", flush=True)
            # Fuera de C:\IA_Pruebas: así el siguiente motor no puede encontrar lo que entregó este (Hermes tiene terminal).
            destino = ARCHIVO / f"{motor}_p{pasada}" / e.id
            try:
                await limpiar_apps(pool)
                exp = pathlib.Path.home() / "Documents" / "BricsCAD-MCP Exports" / "drawings"
                t_ini = min([f.stat().st_mtime for f in w.glob("encargo*.txt")] or [time.time()])
                for fx in (exp.iterdir() if exp.exists() and not SIN_APPS else []):
                    if fx.is_file() and fx.stat().st_mtime >= t_ini:
                        (w / "entrega_exportaciones").mkdir(exist_ok=True); shutil.move(str(fx), str(w / "entrega_exportaciones" / fx.name))
                shutil.rmtree(destino, ignore_errors=True); destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(w), str(destino)); reg["archivado_en"] = str(destino)
            except Exception as ex:
                reg["archivado_en"] = f"NO ARCHIVADO: {ex!r}"
            (cres / f"{e.id}.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
            with open(cres / "resumen.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({k: reg.get(k) for k in ("encargo", "motor", "pasada", "estado", "nota_auto", "segundos_reloj", "rc")}, ensure_ascii=False) + "\n")
    finally:
        await pool.cerrar()
    print(f"FIN nivel2 {motor} p{pasada} {time.strftime('%Y-%m-%d %H:%M:%S')}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--motor", required=True, choices=list(PROVEEDOR))
    ap.add_argument("--pasada", type=int, default=1)
    ap.add_argument("--solo", default="")
    ap.add_argument("--sin-apps", action="store_true", help="no toca QGIS ni BricsCAD (solo encargos que no los necesitan)")
    a = ap.parse_args()
    SIN_APPS = a.sin_apps
    asyncio.run(correr(a.motor, a.pasada, {x.strip() for x in a.solo.split(",") if x.strip()}))
