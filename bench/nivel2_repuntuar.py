"""Vuelve a pasar las comprobaciones del nivel 2 sobre lo archivado (tras corregir una comprobación).
python nivel2_repuntuar.py gufo_p1 [F2,F3]   — F5 no se puede repetir (mira el estado de BricsCAD en el momento)."""
import asyncio, json, pathlib, sys
from nivel2_encargos import POR_ID
from nivel2_hermes import RES


async def main(ejec, solo):
    for f in sorted((RES / ejec).glob("F*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        e = POR_ID[r["encargo"]]
        if (solo and e.id not in solo) or e.id == "F5" or r.get("estado") != "ok":
            continue
        w = pathlib.Path(r["archivado_en"])
        nota, det = await e.comprobar(w, r, None)
        if abs(nota - (r.get("nota_auto") or 0)) > 1e-6:
            print(f"{e.id}: {r.get('nota_auto')} -> {round(nota, 4)}")
            r.setdefault("nota_auto_original", r.get("nota_auto")); r["nota_auto"] = round(nota, 4); r["detalle_auto"] = det
            f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            print(f"{e.id}: sin cambios ({nota:.3f})")

asyncio.run(main(sys.argv[1], set(sys.argv[2].split(",")) if len(sys.argv) > 2 else set()))
