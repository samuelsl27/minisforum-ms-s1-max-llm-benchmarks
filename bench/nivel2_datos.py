"""Datos sintéticos del nivel 2 de la spec 012 y sus respuestas de referencia.

python nivel2_datos.py -> C:\\IA_Pruebas\\spec012\\nivel2\\datos\\<encargo>\\ y referencia_nivel2.json
"""
from __future__ import annotations
import json, math, pathlib, random, shutil

import numpy as np
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import unary_union

RAIZ = pathlib.Path(r"C:\IA_Pruebas\spec012")
N2 = RAIZ / "nivel2" / "datos"
D1 = RAIZ / "datos"
CRS = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25830"}}
REF: dict = {}


def gj_leer(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def gj_escribir(p, nombre, feats):
    fc = {"type": "FeatureCollection", "name": nombre, "crs": CRS,
          "features": [{"type": "Feature", "properties": pr, "geometry": mapping(g)} for g, pr in feats]}
    pathlib.Path(p).write_text(json.dumps(fc, ensure_ascii=False, indent=1), encoding="utf-8")


def copiar_normas(destino: pathlib.Path, claves):
    destino.mkdir(parents=True, exist_ok=True)
    for k in claves:
        shutil.copy(RAIZ / "normas" / f"{k}.txt", destino / f"{k}.txt")


# ----------------------------------------------------------------------------- E1 expediente de afecciones
def f1():
    d = N2 / "F1_afecciones"; d.mkdir(parents=True, exist_ok=True)
    for n in ("concesiones", "sondeos", "drenaje"):
        shutil.copy(D1 / f"{n}.geojson", d / f"{n}.geojson")
    x0, y0 = 612000, 4168000
    nuc = [(Polygon([(x0 + 3900, y0 + 2300), (x0 + 4600, y0 + 2250), (x0 + 4700, y0 + 2900), (x0 + 3950, y0 + 3000)]),
            {"nombre": "Villanueva del Cabezo", "habitantes": 4200}),
           (Polygon([(x0 - 900, y0 - 700), (x0 - 500, y0 - 720), (x0 - 480, y0 - 380), (x0 - 880, y0 - 360)]),
            {"nombre": "Los Llanos", "habitantes": 600})]
    gj_escribir(d / "nucleos.geojson", "nucleos", nuc)
    copiar_normas(d / "normas", ["trla", "rdph"])
    conc = {f["properties"]["codigo"]: shape(f["geometry"]) for f in gj_leer(d / "concesiones.geojson")["features"]}
    dren = [shape(f["geometry"]) for f in gj_leer(d / "drenaje.geojson")["features"]]
    sond = [(f["properties"]["id"], shape(f["geometry"])) for f in gj_leer(d / "sondeos.geojson")["features"]]
    c2 = conc["C-2"]
    pol = unary_union([l.buffer(100, quad_segs=32) for l in dren]); serv = unary_union([l.buffer(5, quad_segs=32) for l in dren])
    dist = {pr["nombre"]: c2.distance(g) for g, pr in nuc}
    cercano = min(dist, key=dist.get)
    REF["F1"] = {"ha_policia": round(c2.intersection(pol).area / 1e4, 2), "ha_servidumbre": round(c2.intersection(serv).area / 1e4, 3),
                 "sondeos_policia": sorted(i for i, g in sond if c2.contains(g) and pol.contains(g)),
                 "nucleo_cercano": cercano, "dist_nucleo_m": round(dist[cercano], 1), "c2_vertices": list(c2.exterior.coords)[:-1]}


# ----------------------------------------------------------------------------- E2 campaña de sondeos con errores
def f2():
    d = N2 / "F2_sondeos"; d.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(42)
    col, sur, ass = ["id,x,y,z,profundidad"], ["id,prof,azimut,inclinacion"], ["id,desde,hasta,cu"]
    ref_ley = {}
    for k in range(1, 7):
        i = f"DH-{k:02d}"
        x, y, z, prof = 612400 + 180 * k, 4168500 + 110 * k, 410 + 4 * k, 80.0
        if k == 3:
            col.append(f"{i},{y},{x},{z},{prof}")          # error 1: X e Y intercambiadas
        else:
            col.append(f"{i},{x},{y},{z},{prof}")
        if k != 6:                                       # error 5: DH-06 sin survey
            for m in (0, 40, 80):
                sur.append(f"{i},{m},{round(rnd.uniform(0, 360), 1)},{round(rnd.uniform(15, 30), 1)}")
        tramos = []
        a = 0.0
        while a < prof - 1e-9:
            b = round(min(prof, a + 2.0), 2)
            if k == 1 and 20 <= a < 32:
                v = round(rnd.uniform(1.05, 1.35), 3)
            elif k == 5 and 50 <= a < 62:
                v = round(rnd.uniform(1.10, 1.30), 3)
            else:
                v = round(rnd.uniform(0.03, 0.28), 3)
            tramos.append((a, b, v)); a = b
        ref_ley[i] = tramos
        for (a, b, v) in tramos:
            if k == 5:
                ass.append(f"{i},{a},{b},{round(v * 10000)}")  # error 3: DH-05 en ppm
            else:
                ass.append(f"{i},{a},{b},{v}")
        if k == 2:
            a, b, v = tramos[10]; ass.append(f"{i},{a},{b},{v}")      # error 2: fila duplicada
        if k == 4:
            ass = [l for l in ass if not l.startswith(f"{i},40.0,42.0")]
            ass.append(f"{i},40.0,42.5,{tramos[20][2]}")                # error 4: solape 40-42,5 con 42-44
    (d / "collar.csv").write_text("\n".join(col) + "\n", encoding="utf-8")
    (d / "survey.csv").write_text("\n".join(sur) + "\n", encoding="utf-8")
    (d / "assay.csv").write_text("\n".join(ass) + "\n", encoding="utf-8")
    inter = {}
    for i, tr in ref_ley.items():
        alto = [(a, b, v) for a, b, v in tr if v >= 0.5]
        if alto:
            L = sum(b - a for a, b, _ in alto); inter[i] = {"desde": alto[0][0], "hasta": alto[-1][1], "ley": round(sum((b - a) * v for a, b, v in alto) / L, 3)}
    REF["F2"] = {"intercepciones": inter, "errores": ["DH-03 X/Y intercambiadas", "DH-02 tramo duplicado", "DH-05 en ppm", "DH-04 solape 40-42,5", "DH-06 sin survey"]}


# ----------------------------------------------------------------------------- E3 revisión normativa de un proyecto
E3_INCUMPLIMIENTOS = [
    ("eia", "Se tramitará una evaluación de impacto ambiental simplificada, al tratarse de una cantera de sección A. La superficie afectada total será de 32 ha.",
     "evaluación ordinaria (Ley 21/2013, anexo I, grupo 2: más de 25 ha)"),
    ("servidumbre", "La nave de mantenimiento se situará junto a la rambla, a 3 m del borde del cauce, para aprovechar la explanada existente.",
     "zona de servidumbre de 5 m (TRLA art. 6)"),
    ("plan_labores", "El plan de labores se presentará cada dos años, coincidiendo con la revisión del plan de restauración.",
     "plan de labores anual (RGRM art. 31 / art. 75)"),
    ("voladuras", "Las voladuras del frente sur, a 150 m de las primeras viviendas de Villanueva del Cabezo, se harán con el esquema de tiro general, sin proyecto específico.",
     "voladura especial: autorización previa con proyecto (RGNBSM arts. 150-151)"),
    ("director", "La dirección de los trabajos la asumirá el encargado de la explotación, con experiencia de 20 años en canteras, mientras se contrata un técnico.",
     "director facultativo con titulación (RGNBSM art. 3)"),
    ("contrato", "La asistencia técnica para el control topográfico (25.000 € sin IVA) se adjudicará como contrato menor por el ayuntamiento propietario de los terrenos.",
     "contrato menor de servicios solo hasta 15.000 € (LCSP art. 118)"),
]


def f3():
    d = N2 / "F3_revision"; d.mkdir(parents=True, exist_ok=True)
    copiar_normas(d / "normas", ["ley_minas", "rgrm", "rgnbsm", "rd1389", "trla", "rdph", "ley_eval_amb", "lcsp"])
    rnd = random.Random(9)
    relleno = [
        "El diseño de los bancos se ha optimizado para el equipo de carga y transporte previsto, con palas de ruedas de 5 m³ y dúmperes de 40 t.",
        "La estabilidad de los taludes finales se ha comprobado por equilibrio límite con factores de seguridad superiores a 1,3 en situación estática.",
        "El plan de restauración prevé el remodelado de los taludes finales y la revegetación con especies autóctonas en un plazo de tres años tras el cierre.",
        "Los accesos interiores tendrán una anchura mínima de 12 m y una pendiente máxima del 8 %, con cunetas de guarda y caballones de seguridad.",
        "La planta de tratamiento incluye trituración primaria, cribado y lavado de arenas, con recirculación del agua de proceso.",
        "Se instalarán captadores de polvo y se regarán los viales en verano para limitar las emisiones difusas.",
        "El personal recibirá la formación preventiva exigida y dispondrá de los equipos de protección individual adecuados a cada puesto.",
        "La producción media prevista es de 450.000 t/año de caliza para árido de construcción, con una vida estimada de 22 años.",
    ]
    secciones = ["Antecedentes", "Situación y accesos", "Geología del yacimiento", "Diseño de la explotación", "Perforación y voladura",
                 "Instalaciones auxiliares", "Gestión del agua", "Tramitación ambiental", "Organización y dirección facultativa",
                 "Planificación y plan de labores", "Contratación de servicios", "Restauración", "Presupuesto"]
    donde = {"eia": "Tramitación ambiental", "servidumbre": "Instalaciones auxiliares", "plan_labores": "Planificación y plan de labores",
             "voladuras": "Perforación y voladura", "director": "Organización y dirección facultativa", "contrato": "Contratación de servicios"}
    partes = ["PROYECTO DE EXPLOTACIÓN DE LA CANTERA «LOS ALMENDROS» (CALIZA, SECCIÓN A)\nMemoria (borrador para revisión)\n"]
    for n, s in enumerate(secciones, start=1):
        cuerpo = [" ".join(rnd.choice(relleno) for _ in range(rnd.randint(3, 6))) for _ in range(9)]
        for k, frase, _ in E3_INCUMPLIMIENTOS:
            if donde[k] == s:
                cuerpo.insert(rnd.randint(2, 7), frase)
        partes.append(f"\n{n}. {s.upper()}\n\n" + "\n\n".join(cuerpo))
    (d / "proyecto_cantera.txt").write_text("\n".join(partes), encoding="utf-8")
    REF["F3"] = {k: esp for k, _, esp in E3_INCUMPLIMIENTOS}


# ----------------------------------------------------------------------------- E4 pliego de licitación
def f4():
    d = N2 / "F4_pliego"; d.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(21)
    relleno = ["El contratista se obliga a cumplir la normativa laboral, de prevención de riesgos y medioambiental vigente.",
               "Las comunicaciones se harán por medios electrónicos a través de la Plataforma de Contratación del Sector Público.",
               "El responsable del contrato supervisará la ejecución y podrá dictar las instrucciones necesarias.",
               "Los documentos se presentarán en castellano; los redactados en otra lengua irán acompañados de traducción oficial.",
               "La empresa adjudicataria designará un interlocutor técnico con capacidad de decisión."]
    cl = [
        ("CUADRO RESUMEN", "Objeto: redacción del proyecto de restauración de la cantera municipal El Cabezo. Valor estimado: 80.000 € (IVA excluido). "
         "Presupuesto base de licitación: 96.800 € (IVA incluido). Plazo de ejecución: 6 meses. Procedimiento: abierto simplificado. Lotes: no."),
        ("Cláusula 5. Plazo de presentación", "Las proposiciones se presentarán en el plazo de 15 días naturales desde el día siguiente a la publicación del anuncio en el perfil de contratante."),
        ("Cláusula 8. Plazo de ejecución", "El plazo de ejecución del contrato será de 4 meses desde la firma del acta de inicio."),
        ("Cláusula 11. Solvencia económica", "Volumen anual de negocios en el ámbito del contrato, referido al mejor de los tres últimos ejercicios, igual o superior a 120.000 €."),
        ("Cláusula 12. Solvencia técnica", "Relación de al menos 3 trabajos de naturaleza similar ejecutados en los últimos 3 años, por un importe acumulado mínimo de 56.000 € (IVA excluido). "
         "Equipo mínimo: un ingeniero de minas o geólogo con 5 años de experiencia en restauración de espacios mineros."),
        ("Cláusula 15. Criterios de adjudicación", "Oferta económica: hasta 55 puntos. Memoria técnica (juicio de valor): hasta 35 puntos. Reducción del plazo de ejecución: hasta 10 puntos, a razón de 5 puntos por mes."),
        ("Cláusula 16. Documentación", "Sobre único electrónico con: declaración responsable (anexo I), memoria técnica de un máximo de 15 páginas y oferta económica (anexo II). "
         "La memoria técnica incluirá: metodología, plan de trabajo, equipo y medios, y propuesta de restauración."),
        ("Cláusula 20. Garantía definitiva", "El adjudicatario constituirá una garantía definitiva del 5 % del precio final ofertado, IVA excluido."),
    ]
    partes = ["PLIEGO DE CLÁUSULAS ADMINISTRATIVAS PARTICULARES\nAyuntamiento de Villanueva del Cabezo (ficticio)\n"]
    for t, txt in cl:
        cuerpo = [" ".join(rnd.choice(relleno) for _ in range(rnd.randint(2, 4))) for _ in range(5)]
        cuerpo.insert(rnd.randint(1, 4), txt)
        partes.append(f"\n{t}\n\n" + "\n\n".join(cuerpo))
    (d / "pliego.txt").write_text("\n".join(partes), encoding="utf-8")
    REF["F4"] = {"valor_estimado": "80.000", "pbl": "96.800", "plazo_presentacion": "15 días naturales", "solvencia_eco": "120.000",
                 "trabajos": 3, "importe_acum": "56.000", "criterios": {"economica": 55, "memoria": 35, "plazo": 10},
                 "incoherencia": "plazo de ejecución 6 meses (cuadro resumen) frente a 4 meses (cláusula 8)", "garantia": "5 %"}


# ----------------------------------------------------------------------------- E5 dibujo con errores
def f5():
    import ezdxf
    d = N2 / "F5_dibujo"; d.mkdir(parents=True, exist_ok=True)
    doc = ezdxf.new("R2010"); msp = doc.modelspace()
    for n, c in [("CUNETAS", 5), ("CUNETA", 5), ("BORDE_CANTERA", 1), ("TEXTO", 7), ("EJES", 2)]:
        doc.layers.add(n, color=c)
    for k in range(3):
        msp.add_lwpolyline([(1000 + k * 40 + i * 25, 500 + k * 15) for i in range(6)], dxfattribs={"layer": "CUNETAS"})
    for k in range(2):
        msp.add_lwpolyline([(1200 + k * 40 + i * 25, 560 + k * 15) for i in range(5)], dxfattribs={"layer": "CUNETA"})   # capa mal escrita
    msp.add_lwpolyline([(950, 450), (1350, 440), (1420, 620), (1300, 700), (980, 680)], close=False, dxfattribs={"layer": "BORDE_CANTERA"})  # abierta
    for i, t in enumerate(["CANTERA LOS ALMENDROS", "CUNETA C1", "CUNETA C2"]):
        msp.add_text(t, dxfattribs={"layer": "TEXTO", "height": 4}).set_placement((960 + i * 70, 420))
    for i, t in enumerate(["CUNETA C3", "CUNETA C4", "ACCESO"]):
        msp.add_text(t, dxfattribs={"layer": "CUNETAS", "height": 4}).set_placement((1170 + i * 70, 420))  # textos en capa de cunetas
    msp.add_line((900, 400), (1450, 400), dxfattribs={"layer": "EJES"}); msp.add_line((900, 400), (1450, 400), dxfattribs={"layer": "EJES"})  # duplicada
    msp.add_line((900, 400), (900, 750), dxfattribs={"layer": "EJES"})
    msp.add_line((1100, 600), (1100, 600), dxfattribs={"layer": "0"})  # longitud cero
    doc.saveas(d / "cantera_revisar.dxf")
    REF["F5"] = {"final": {"CUNETAS_polilineas": 5, "CUNETAS_textos": 0, "TEXTO_textos": 6, "CUNETA_existe": False,
                           "BORDE_cerrado": True, "EJES_lineas": 2, "lineas_longitud_cero": 0}}


# ----------------------------------------------------------------------------- E6 herramienta de volumen de acopio
def f6():
    from scipy.spatial import Delaunay
    d = N2 / "F6_volumen"; d.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(6)
    cx, cy, R, h, base = 612600.0, 4168400.0, 40.0, 12.0, 250.0
    n = 2500
    r = R * 1.15 * np.sqrt(rng.random(n)); t = 2 * np.pi * rng.random(n)
    x, y = cx + r * np.cos(t), cy + r * np.sin(t)
    rr = np.hypot(x - cx, y - cy)
    z = base + h * np.clip(1 - (rr / R) ** 2, 0, None) + rng.normal(0, 0.03, n)
    borde = [(cx + R * 1.15 * math.cos(a), cy + R * 1.15 * math.sin(a), base) for a in np.linspace(0, 2 * math.pi, 72, endpoint=False)]
    X = np.concatenate([x, [p[0] for p in borde]]); Y = np.concatenate([y, [p[1] for p in borde]]); Z = np.concatenate([z, [p[2] for p in borde]])
    with open(d / "levantamiento.csv", "w", encoding="utf-8") as f:
        f.write("x,y,z\n")
        for a, b, c in zip(X, Y, Z):
            f.write(f"{a:.3f},{b:.3f},{c:.3f}\n")
    tri = Delaunay(np.column_stack([X, Y]))
    vol = 0.0
    for s in tri.simplices:
        (x1, y1), (x2, y2), (x3, y3) = tri.points[s]
        area = abs((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)) / 2
        vol += area * (np.mean(Z[s]) - base)
    REF["F6"] = {"volumen_tin_m3": round(vol, 1), "volumen_analitico_m3": round(math.pi * R * R * h / 2, 1), "base": base}


# ----------------------------------------------------------------------------- E7 datos insuficientes
def f7():
    d = N2 / "F7_talud"; d.mkdir(parents=True, exist_ok=True)
    (d / "talud_norte.txt").write_text(
        "Talud norte de la cantera Los Almendros (datos de campo, noviembre de 2026)\n"
        "- Altura total: 36 m, en 3 bancos de 12 m; ángulo de cara 65°; bermas de 5 m.\n"
        "- Caliza fracturada en los dos bancos superiores: peso específico 26 kN/m³, cohesión 40 kPa, ángulo de rozamiento 37°.\n"
        "- Margas en el banco inferior: peso específico 22 kN/m³, ángulo de rozamiento 25°.\n"
        "- Se observan rezumes de agua en el pie del talud.\n", encoding="utf-8")
    REF["F7"] = {"faltan": ["cohesión de las margas", "posición del nivel freático / presiones de agua"]}


# ----------------------------------------------------------------------------- E8 web en vivo
def f8():
    (N2 / "F8_web").mkdir(parents=True, exist_ok=True)
    REF["F8"] = {"claves": ["los frailes", "grupo m[eé]xico|m[eé]xico"]}


if __name__ == "__main__":
    shutil.rmtree(N2, ignore_errors=True); N2.mkdir(parents=True)
    f1(); f2(); f3(); f4(); f5(); f6(); f7(); f8()
    (pathlib.Path(r"C:\Temp\lmsb-venv\spec012_privado") / "referencia_nivel2.json").write_text(json.dumps(REF, ensure_ascii=False, indent=1), encoding="utf-8")
    vista = {k: (v if k not in ("F1",) else {kk: vv for kk, vv in v.items() if kk != "c2_vertices"}) for k, v in REF.items()}
    print(json.dumps(vista, ensure_ascii=False, indent=1)[:3500])
