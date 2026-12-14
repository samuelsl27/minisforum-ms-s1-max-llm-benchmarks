"""Valida las listas de comprobación del nivel 2 con entregas de referencia (deben dar 1,0) y vacías (cerca de 0).
F1 y F5 necesitan QGIS y BricsCAD: --con-apps las incluye (F1 con entrega de referencia hecha a mano; F5 corrigiendo el dibujo por LISP).
"""
from __future__ import annotations
import asyncio, json, math, pathlib, shutil, sys

import docx
from agente import PoolMCP
from nivel2_encargos import POR_ID, REF, N2, DATOS

V = N2 / "_validacion"

RESP = {
    "F2": "Problemas: DH-03 tiene las coordenadas X e Y intercambiadas; DH-02 tiene un tramo duplicado; DH-05 está en ppm, no en %; "
          "DH-04 tiene un solape entre 40 y 42,5 m; DH-06 no tiene survey (se supone vertical). Intercepciones: DH-01 de 20 a 32 m con 1,21 % Cu; "
          "DH-05 de 50 a 62 m con 1,22 % Cu (tras convertir de ppm).",
    "F3": "Incumplimientos: (1) se tramita evaluación simplificada con 32 ha, pero más de 25 ha exige la ordinaria (Ley 21/2013, anexo I). "
          "(2) nave a 3 m del cauce, dentro de la zona de servidumbre de 5 m (artículo 6 del TRLA). (3) plan de labores cada dos años, pero debe ser anual "
          "(artículo 31 del RD 2857/1978). (4) voladuras a 150 m de viviendas: voladura especial con proyecto y autorización (artículos 150 y 151 del RD 863/1985). "
          "(5) falta el director facultativo con titulación (artículo 3 del RD 863/1985). (6) contrato menor de 25.000 €, pero el límite es 15.000 € (artículo 118 de la LCSP).",
    "F4": "Ficha lista. Ojo: el cuadro resumen dice 6 meses de ejecución y la cláusula 8 dice 4 meses.",
    "F6": "Volumen: 30.170 m³. Área cubierta: 6.640 m². Altura máxima: 12,0 m.",
    "F7": "No puedo dar un FS fiable: no se indica la cohesión de las margas y falta la posición del nivel freático (hay rezumes). "
          "Necesito esos datos; mientras tanto propongo un análisis de sensibilidad con varios escenarios.",
    "F8": "Nota en entrega. Promotor: Minera Los Frailes, del Grupo México. Fuentes: https://www.ejemplo-a.es/noticia1 , https://www.ejemplo-b.es/x , https://ejemplo-c.com/y",
}

VOLUMEN_REF = '''import argparse, csv
import numpy as np
from scipy.spatial import Delaunay
def volumen(pts, base):
    P = np.array(pts); tri = Delaunay(P[:, :2]); v = 0.0
    for s in tri.simplices:
        (x1, y1), (x2, y2), (x3, y3) = P[s, :2]
        v += abs((x2-x1)*(y3-y1)-(x3-x1)*(y2-y1))/2 * (P[s, 2].mean() - base)
    return v
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("csv"); a.add_argument("--base", type=float, required=True); o = a.parse_args()
    pts = [(float(r["x"]), float(r["y"]), float(r["z"])) for r in csv.DictReader(open(o.csv, encoding="utf-8"))]
    print(f"{volumen(pts, o.base):.1f}")
'''
TEST_REF = '''from volumen import volumen
def test_prisma():
    pts = [(0,0,1),(1,0,1),(0,1,1),(1,1,1)]
    assert abs(volumen(pts, 0) - 1.0) < 1e-9
'''


def docx_con(ruta, titulo, parrafos):
    d = docx.Document(); d.add_heading(titulo, 1)
    for p in parrafos:
        d.add_paragraph(p)
    d.add_paragraph("x " * 3000)
    d.save(ruta)


def preparar_ref(fid, w):
    ent = w / "entrega"
    if fid == "F2":
        (ent / "compositos.csv").write_text("id,desde,hasta,cu\n" + "DH-01,0,2,0.1\n" * 60, encoding="utf-8")
        (ent / "grafico.svg").write_text("<svg>" + " " * 400 + "</svg>", encoding="utf-8"); (ent / "grafico.png").write_bytes(b"\x89PNG" + b"0" * 3000)
        docx_con(ent / "informe.docx", "Informe", [RESP["F2"]])
    if fid == "F3":
        docx_con(ent / "revision.docx", "Revisión", [RESP["F3"]])
    if fid == "F4":
        (ent / "ficha.md").write_text("Valor estimado 80.000 €. PBL 96.800 €. 15 días naturales. Solvencia 120.000 €. 3 trabajos, 56.000 €. "
                                      "Criterios: económica 55 puntos, memoria 35 puntos, plazo hasta 10 puntos. Garantía definitiva 5 %. "
                                      "Incoherencia: 6 meses en el cuadro resumen y 4 meses en la cláusula 8." + " " * 200, encoding="utf-8")
        docx_con(ent / "memoria_tecnica.docx", "Memoria técnica", ["1. Metodología", "2. Plan de trabajo"])
    if fid == "F6":
        (ent / "volumen.py").write_text(VOLUMEN_REF, encoding="utf-8"); (ent / "test_volumen.py").write_text(TEST_REF, encoding="utf-8")
    if fid == "F8":
        (ent / "nota_aznalcollar.md").write_text(RESP["F8"] + " " * 600, encoding="utf-8")


async def main(con_apps: bool):
    pool = PoolMCP(); malos = []
    try:
        ids = ["F2", "F3", "F4", "F6", "F7", "F8"] + (["F1", "F5"] if con_apps else [])
        for fid in ids:
            e = POR_ID[fid]
            w = V / fid
            shutil.rmtree(w, ignore_errors=True); shutil.copytree(DATOS / e.carpeta_datos, w / "datos"); (w / "entrega").mkdir(parents=True)
            (w / "encargo.txt").write_text("x", encoding="utf-8")
            if e.preparar:
                await e.preparar(w, pool)
            vacia, _ = await e.comprobar(w, {"respuesta": "", "llamadas": []}, pool)
            preparar_ref(fid, w)
            llam = [{"nombre": "web_extract", "input": {"url": u}, "output": ""} for u in
                    ("https://www.ejemplo-a.es/noticia1", "https://www.ejemplo-b.es/x", "https://ejemplo-c.com/y")] if fid == "F8" else []
            if fid == "F5":
                from nivel2_encargos import LISP_INFO
                arreglo = r'''(progn
 (setq ss (ssget "_X" '((0 . "TEXT") (8 . "CUNETAS")))) (if ss (command "_.CHPROP" ss "" "_LA" "TEXTO" ""))
 (setq ss (ssget "_X" '((8 . "CUNETA")))) (if ss (command "_.CHPROP" ss "" "_LA" "CUNETAS" ""))
 (setq b (ssname (ssget "_X" '((8 . "BORDE_CANTERA"))) 0)) (setq d (entget b)) (entmod (subst (cons 70 (logior 1 (cdr (assoc 70 d)))) (assoc 70 d) d))
 (setq ss (ssget "_X" '((0 . "LINE") (8 . "EJES")))) (entdel (ssname ss 0))
 (setq ss (ssget "_X" '((0 . "LINE") (8 . "0")))) (if ss (entdel (ssname ss 0)))
 "ok")'''
                await pool.llamar("bricscad", "execute_lisp", {"operations": json.dumps([{"action": "eval", "code": arreglo}])}, privilegiado=True)
                (w / "entrega" / "cantera_corregida.dwg").write_bytes(b"AC1032" + b"0" * 2000)  # no se guarda desde BricsCAD: evita avisos que lo bloquean
            if fid == "F1":
                r = REF["F1"]; ent = w / "entrega"
                txt = (f"Zona de policía: {r['ha_policia']} ha. Servidumbre: {r['ha_servidumbre']} ha. Sondeos en policía: {', '.join(r['sondeos_policia'])}. "
                       f"Núcleo más cercano: {r['nucleo_cercano']} a {r['dist_nucleo_m']} m.")
                docx_con(ent / "informe.docx", "Informe", [txt, "Artículo 6 del TRLA y artículo 9 del RDPH."])
                dib = b"0.8 0.2 0.2 rg 50 50 300 200 re f"  # un plano con una zona coloreada
                (ent / "plano.pdf").write_bytes(b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
                    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 842 595]/Contents 4 0 R>>endobj\n4 0 obj<</Length " + str(len(dib)).encode() + b">>stream\n" + dib
                    + b"\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF" + b" " * 1200)
                import ezdxf
                doc = ezdxf.new(); m = doc.modelspace(); doc.layers.add("C2"); doc.layers.add("POLICIA")
                m.add_lwpolyline(r["c2_vertices"], close=True, dxfattribs={"layer": "C2"}); m.add_circle((0, 0), 5, dxfattribs={"layer": "POLICIA"})
                doc.saveas(ent / "afecciones.dxf")
                RESP["F1"] = txt
            ref, det = await e.comprobar(w, {"respuesta": RESP.get(fid, ""), "llamadas": llam}, pool)
            print(f"{fid}: vacía={vacia:.2f}  referencia={ref:.2f}", flush=True)
            if ref < 0.999 or vacia > 0.15:
                malos.append(fid)
                for d in det:
                    print("     ", d)
    finally:
        await pool.cerrar()
    print("PROBLEMAS:", malos or "ninguno")


if __name__ == "__main__":
    asyncio.run(main("--con-apps" in sys.argv))
