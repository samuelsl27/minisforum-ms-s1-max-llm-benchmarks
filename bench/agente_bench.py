"""Ejecuta la batería de la spec 012 contra un motor (gufo o LM Studio) y guarda todo.

Uso:
  python agente_bench.py --url http://127.0.0.1:8080/v1 --motor gufo --pasada 1 [--solo A1,B2] [--modelo ID]
Resultados: specs/012-.../resultados/<motor>_p<pasada>/<tarea>.json y resumen.jsonl
"""
from __future__ import annotations
import argparse, asyncio, base64, hashlib, json, pathlib, shutil, time, traceback

import agente
from agente import RAIZ, PoolMCP
from tareas_agente import SISTEMA, TAREAS, Ctx, brics, limpiar

RES = pathlib.Path(__file__).resolve().parent.parent / "results" / "agent-tasks"


def _compactar(msgs: list[dict]) -> list[dict]:
    """Los textos de entrada muy largos (leyes, informe) se guardan como referencia, no enteros."""
    out = []
    for m in msgs:
        c = m.get("content")
        if isinstance(c, str) and len(c) > 20000:
            m = {**m, "content": c[:3000] + f"\n[... {len(c)} caracteres en total, sha256 {hashlib.sha256(c.encode()).hexdigest()[:16]}]"}
        out.append(m)
    return out


async def disponible(pool: PoolMCP, prog: str) -> str | None:
    try:
        if prog == "qgis":
            r = await pool.llamar("qgis", "system", {"action": "ping", "params": {}}, privilegiado=True, timeout=30)
            return None if r["ok"] and "error" not in r["texto"].lower()[:200] else r["texto"][:300]
        if prog == "bricscad":
            r = await pool.llamar("bricscad", "manage_session", {"operations": json.dumps([{"action": "connect"}, {"action": "status"}])},
                                  privilegiado=True, timeout=60)
            return None if '"connected": true' in r["texto"].replace(" ", "").replace('"connected":true', '"connected": true') or "Connected" in r["texto"] else r["texto"][:300]
    except Exception as e:
        return repr(e)
    return None


async def vista_bricscad(ctx: Ctx, destino: pathlib.Path):
    try:
        await brics(ctx, "manage_session", operations=json.dumps([{"action": "zoom_extents"}]))
        r = await ctx.pool.llamar("bricscad", "manage_session", {"operations": json.dumps([{"action": "export_view"}])},
                                  privilegiado=True, carpeta_imagenes=destino.parent)
        if r["imagenes"]:
            shutil.move(r["imagenes"][0], destino)
            return str(destino)
    except Exception:
        pass
    return None


async def correr(url: str, motor: str, pasada: int, solo: set[str], modelo: str | None):
    modelo = modelo or agente.modelo_por_defecto(url)
    carpeta_res = RES / f"{motor}_p{pasada}"
    carpeta_res.mkdir(parents=True, exist_ok=True)
    pool = PoolMCP()
    try:
        for t in TAREAS:
            if solo and t.id not in solo:
                continue
            trabajo = RAIZ / "trabajo" / f"{motor}_p{pasada}" / t.id
            await limpiar(pool, trabajo)
            shutil.rmtree(trabajo.parent / (t.id + "_eval"), ignore_errors=True)
            trabajo.mkdir(parents=True)
            ctx = Ctx(pool=pool, trabajo=trabajo)
            reg = {"tarea": t.id, "bloque": t.bloque, "titulo": t.titulo, "motor": motor, "pasada": pasada, "url": url,
                   "modelo": modelo, "fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "muestreo": agente.MUESTREO}
            print(f"[{time.strftime('%H:%M:%S')}] {motor} p{pasada} {t.id} {t.titulo}", flush=True)
            falta = [p for p in t.necesita if await disponible(pool, p)]
            if falta:
                reg.update({"estado": "no_ejecutada", "motivo": f"programa no disponible: {falta}"})
                print(f"    NO EJECUTADA: {falta}", flush=True)
                (carpeta_res / f"{t.id}.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
                continue
            try:
                if t.preparar:
                    await t.preparar(ctx)
                ctx.t0 = time.time()
                sistema = SISTEMA.format(trabajo=trabajo)
                usuario = t.enunciado.replace("{trabajo}", str(trabajo))
                res = await agente.agente(url, modelo, sistema, usuario, pool, t.servidores, t.locales(ctx),
                                          excluir=t.excluir, max_turnos=t.max_turnos, carpeta=trabajo / "_imagenes")
                auto, det = (await t.comprobar(ctx, res)) if t.comprobar else (None, [])
                # No se usa export_view de BricsCAD: abre un diálogo «Save Png» que bloquea el programa.
                reg.update({"estado": "ok", "nota_auto": round(auto, 4) if auto is not None else None, "detalle_auto": det,
                            "peso_auto": t.peso_auto, "rubrica": t.rubrica, "imagen_para_juez": ctx.extra.get("imagen_para_juez"),
                            "fin": res["fin"], "respuesta": res["respuesta"], "segundos": res["segundos"],
                            "tokens_entrada": res["tokens_entrada"], "tokens_salida": res["tokens_salida"],
                            "n_turnos": len(res["turnos"]), "n_llamadas": len(res["llamadas"]), "bloqueos": res["bloqueos"],
                            "n_herramientas": res["n_herramientas"], "turnos": res["turnos"], "llamadas": res["llamadas"],
                            "mensajes": _compactar(res["mensajes"])})
                print(f"    auto={auto if auto is None else round(auto, 3)}  {res['fin']}  {res['segundos']} s  "
                      f"{len(res['llamadas'])} llamadas  {res['tokens_salida']} tok salida  bloqueos={res['bloqueos']}", flush=True)
                for d in det:
                    print("      " + d, flush=True)
            except Exception as e:
                reg.update({"estado": "error_banco", "error": repr(e), "traza": traceback.format_exc()[-3000:]})
                print(f"    ERROR DEL BANCO: {e!r}", flush=True)
            (carpeta_res / f"{t.id}.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
            with open(carpeta_res / "resumen.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({k: reg.get(k) for k in ("tarea", "bloque", "motor", "pasada", "estado", "nota_auto", "fin",
                                                            "segundos", "n_llamadas", "tokens_salida", "bloqueos")}, ensure_ascii=False) + "\n")
    finally:
        await pool.cerrar()
    print(f"FIN {motor} p{pasada} {time.strftime('%Y-%m-%d %H:%M:%S')}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--motor", required=True)
    ap.add_argument("--pasada", type=int, default=1)
    ap.add_argument("--solo", default="")
    ap.add_argument("--modelo", default="")
    a = ap.parse_args()
    asyncio.run(correr(a.url, a.motor, a.pasada, {x.strip() for x in a.solo.split(",") if x.strip()}, a.modelo or None))
