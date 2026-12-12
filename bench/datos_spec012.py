"""Datos sintéticos de la spec 012 y sus respuestas de referencia (todo reproducible, semilla fija).

python datos_spec012.py  ->  C:\\IA_Pruebas\\spec012\\datos\\ y referencia.json
"""
from __future__ import annotations
import json, math, pathlib, random, textwrap

from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.ops import unary_union

RAIZ = pathlib.Path(r"C:\IA_Pruebas\spec012")
D = RAIZ / "datos"
CRS = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25830"}}
REF: dict = {}


def geojson(nombre, feats):
    D.mkdir(parents=True, exist_ok=True)
    fc = {"type": "FeatureCollection", "name": nombre, "crs": CRS,
          "features": [{"type": "Feature", "properties": p, "geometry": mapping(g)} for g, p in feats]}
    (D / f"{nombre}.geojson").write_text(json.dumps(fc, ensure_ascii=False, indent=1), encoding="utf-8")


# ----------------------------------------------------------------------------- SIG
def sig():
    rnd = random.Random(12)
    x0, y0 = 612000, 4168000
    c1 = Polygon([(x0, y0), (x0 + 1500, y0), (x0 + 1500, y0 + 1200), (x0, y0 + 1200)])
    c2 = Polygon([(x0 + 1500, y0 + 200), (x0 + 2900, y0 + 50), (x0 + 3300, y0 + 1100), (x0 + 2600, y0 + 1700),
                  (x0 + 1700, y0 + 1500)])
    c3 = Polygon([(x0 + 300, y0 + 1400), (x0 + 1400, y0 + 1400), (x0 + 1400, y0 + 2300), (x0 + 300, y0 + 2300)])
    conc = [(c1, {"codigo": "C-1", "nombre": "Los Almendros", "titular": "Áridos del Sur SL", "mineral": "caliza", "seccion": "A"}),
            (c2, {"codigo": "C-2", "nombre": "Cabezo Rojo", "titular": "Minera Cabezo SA", "mineral": "cobre", "seccion": "C"}),
            (c3, {"codigo": "C-3", "nombre": "La Solana", "titular": "Áridos del Sur SL", "mineral": "yeso", "seccion": "A"})]
    geojson("concesiones", conc)
    lit = ["caliza", "marga", "pizarra", "cuarcita", "sulfuros masivos", "gossan"]
    sond = []
    for i in range(1, 46):
        x = x0 + rnd.uniform(-100, 3400); y = y0 + rnd.uniform(-100, 2400)
        prof = round(rnd.uniform(40, 320), 1)
        sond.append((Point(round(x, 2), round(y, 2)), {"id": f"S-{i:02d}", "profundidad": prof,
                     "litologia": rnd.choice(lit), "ley_cu": round(rnd.uniform(0.05, 2.4), 2), "anyo": rnd.randint(2015, 2025)}))
    geojson("sondeos", sond)
    dren = [LineString([(x0 - 200, y0 + 900), (x0 + 900, y0 + 700), (x0 + 1900, y0 + 950), (x0 + 2700, y0 + 800), (x0 + 3600, y0 + 1000)]),
            LineString([(x0 + 2200, y0 - 300), (x0 + 2300, y0 + 400), (x0 + 2250, y0 + 850)]),
            LineString([(x0 + 3000, y0 + 2000), (x0 + 2800, y0 + 1500), (x0 + 2600, y0 + 1300)])]
    geojson("drenaje", [(g, {"nombre": n, "tipo": "rambla"}) for g, n in zip(dren, ["Rambla del Cabezo", "Barranco Hondo", "Barranco de la Solana"])])
    dentro = [(g, p) for g, p in sond if c2.contains(g)]
    REF["A1"] = {"n": len(dentro), "media_prof": round(sum(p["profundidad"] for _, p in dentro) / len(dentro), 2),
                 "ids": sorted(p["id"] for _, p in dentro)}
    banda = unary_union([l.buffer(100, quad_segs=32) for l in dren])
    REF["A2"] = {"ha_afectada": round(c2.intersection(banda).area / 10000, 2), "ha_c2": round(c2.area / 10000, 2)}
    REF["A8"] = {"puntos": {p["id"]: [g.x, g.y] for g, p in dentro}}
    REF["A3"] = {"n_sondeos": len(sond)}


# ----------------------------------------------------------------------------- DXF
def dxf():
    import ezdxf
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    for n, c in [("CUNETAS", 5), ("BORDE_CANTERA", 1), ("PERFIL_EXISTENTE", 3), ("TEXTO", 7), ("EJES", 2)]:
        doc.layers.add(n, color=c)
    rnd = random.Random(5)
    cunetas = []
    for k in range(4):
        pts = [(1000 + k * 40 + i * 25, 500 + rnd.uniform(-8, 8) + k * 15) for i in range(6 + k)]
        msp.add_lwpolyline(pts, dxfattribs={"layer": "CUNETAS"})
        cunetas.append(LineString(pts).length)
    borde = [(950, 450), (1350, 440), (1420, 620), (1300, 700), (980, 680)]
    msp.add_lwpolyline(borde, close=True, dxfattribs={"layer": "BORDE_CANTERA"})
    perfil = [(0, 300), (20, 302.5), (45, 306), (70, 312), (90, 320), (120, 331), (150, 338)]
    msp.add_lwpolyline([(1000 + x, 200 + z - 300) for x, z in perfil], dxfattribs={"layer": "PERFIL_EXISTENTE"})
    for i, t in enumerate(["CANTERA LOS ALMENDROS", "CUNETA C1", "CUNETA C2", "CUNETA C3", "CUNETA C4"]):
        msp.add_text(t, dxfattribs={"layer": "TEXTO", "height": 4}).set_placement((960 + i * 70, 420))
    msp.add_line((900, 400), (1450, 400), dxfattribs={"layer": "EJES"})
    msp.add_line((900, 400), (900, 750), dxfattribs={"layer": "EJES"})
    D.mkdir(parents=True, exist_ok=True)
    doc.saveas(D / "cantera.dxf")
    REF["A5"] = {"por_capa": {"CUNETAS": 4, "BORDE_CANTERA": 1, "PERFIL_EXISTENTE": 1, "TEXTO": 5, "EJES": 2},
                 "long_cunetas": round(sum(cunetas), 2)}
    # A4: perfil a dibujar y diseño de talud
    tabla = [(0, 400.0), (15, 401.2), (30, 403.5), (45, 408.9), (60, 418.0), (75, 427.4), (90, 433.0), (105, 435.1)]
    h, ang, berma, pie = 10.0, 60.0, 5.0, (20.0, 400.0)
    vs = [pie]
    x, z = pie
    for b in range(3):
        x += h / math.tan(math.radians(ang)); z += h; vs.append((round(x, 3), z))
        if b < 2:
            x += berma; vs.append((round(x, 3), z))
    REF["A4"] = {"tabla": tabla, "talud": vs}


# ----------------------------------------------------------------------------- informe largo (E2)
def informe_largo():
    rnd = random.Random(77)
    clave = {
        "reservas_probadas_mt": "18,4", "ley_media_cu": "0,87", "produccion_anual_kt": "1.250", "vida_anyos": "14",
        "capex_meur": "312", "opex_eur_t": "21,6", "van_meur": "146", "tir": "17,8", "plantilla": "386", "agua_hm3": "1,9"}
    frases = [
        "El equipo técnico revisó la documentación disponible y contrastó los datos de campo con los registros históricos.",
        "Las condiciones de acceso al emplazamiento se consideran adecuadas para el tránsito de maquinaria pesada.",
        "La campaña de sondeos permitió acotar la geometría del cuerpo mineralizado en profundidad.",
        "Se mantuvieron reuniones con los ayuntamientos del entorno para explicar el alcance del proyecto.",
        "La caracterización geotécnica del macizo rocoso se basó en el índice RMR y en ensayos de laboratorio.",
        "El plan de restauración contempla la revegetación progresiva de las escombreras con especies autóctonas.",
        "La red de drenaje superficial se dimensionó para un periodo de retorno de 100 años.",
        "El análisis de sensibilidad muestra que el precio del metal es la variable de mayor influencia.",
    ]
    secciones = ["Antecedentes", "Marco geológico", "Campañas de investigación", "Estimación de recursos y reservas",
                 "Diseño de la explotación", "Planta de tratamiento", "Gestión del agua", "Medio ambiente y restauración",
                 "Aspectos sociales", "Recursos humanos", "Estudio económico", "Riesgos y oportunidades", "Conclusiones"]
    hechos = {
        "Estimación de recursos y reservas": [
            f"Las reservas probadas y probables se estiman en {clave['reservas_probadas_mt']} Mt con una ley media de {clave['ley_media_cu']} % Cu.",
            "En la estimación preliminar de 2019, hoy sustituida, se manejaban 15,2 Mt al 0,93 % Cu."],
        "Diseño de la explotación": [
            f"El ritmo de producción previsto es de {clave['produccion_anual_kt']} kt de mineral al año, lo que da una vida de la mina de {clave['vida_anyos']} años."],
        "Estudio económico": [
            f"La inversión inicial (CAPEX) asciende a {clave['capex_meur']} M€ y el coste de operación a {clave['opex_eur_t']} €/t tratada.",
            f"Con un precio del cobre de 9.000 $/t, el VAN al 8 % es de {clave['van_meur']} M€ y la TIR de {clave['tir']} %.",
            "Un escenario pesimista, con el cobre a 7.500 $/t, reduce el VAN a 61 M€."],
        "Recursos humanos": [f"La plantilla directa en régimen de producción será de {clave['plantilla']} personas."],
        "Gestión del agua": [f"El consumo neto de agua nueva será de {clave['agua_hm3']} hm³ al año, tras recircular el 78 % del agua de proceso."],
    }
    partes = ["INFORME TÉCNICO DEL PROYECTO MINERO CABEZO ROJO\nDocumento de síntesis para la toma de decisión de inversión\n"]
    for s in secciones:
        cuerpo = []
        for _ in range(22):
            cuerpo.append(" ".join(rnd.choice(frases) for _ in range(rnd.randint(4, 8))))
        hs = hechos.get(s, [])
        for h_ in hs:
            cuerpo.insert(rnd.randint(2, len(cuerpo) - 2), h_)
        partes.append(f"\n{len(partes)}. {s.upper()}\n\n" + "\n\n".join(cuerpo))
    texto = "\n".join(partes)
    (D / "informe_cabezo_rojo.txt").write_text(texto, encoding="utf-8")
    REF["E2"] = {"cifras": clave, "caracteres": len(texto), "distractores": ["15,2", "0,93", "61"]}


# ----------------------------------------------------------------------------- código (D1-D3)
D1_ENUNCIADO_FORMULA = textwrap.dedent("""\
    Mínima curvatura entre dos estaciones (prof. md1, md2; inclinación I medida desde la vertical hacia abajo; azimut A):
      cos(DL) = cos(I2-I1) - sin(I1)*sin(I2)*(1-cos(A2-A1))
      RF = 1 si DL == 0, si no RF = (2/DL)*tan(DL/2)
      dE = (md2-md1)/2 * (sin(I1)*sin(A1) + sin(I2)*sin(A2)) * RF
      dN = (md2-md1)/2 * (sin(I1)*cos(A1) + sin(I2)*cos(A2)) * RF
      dZ = -(md2-md1)/2 * (cos(I1) + cos(I2)) * RF
    """)

D1_REF = '''\
import csv, math, argparse, json

def leer_csv(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))

def desurvey(collar, survey, prof):
    """Posición (x, y, z) a la profundidad 'prof' por mínima curvatura."""
    x, y, z = float(collar["x"]), float(collar["y"]), float(collar["z"])
    est = sorted(((float(s["prof"]), math.radians(float(s["inclinacion"])), math.radians(float(s["azimut"]))) for s in survey))
    if est[0][0] > 0:
        est.insert(0, (0.0, est[0][1], est[0][2]))
    if est[-1][0] < prof:
        est.append((prof, est[-1][1], est[-1][2]))
    for (m1, i1, a1), (m2, i2, a2) in zip(est, est[1:]):
        if m1 >= prof:
            break
        if m2 > prof:
            m2 = prof  # misma orientación interpolada: se toma la de la estación inferior
        c = math.cos(i2 - i1) - math.sin(i1) * math.sin(i2) * (1 - math.cos(a2 - a1))
        dl = math.acos(max(-1.0, min(1.0, c)))
        rf = 1.0 if dl < 1e-12 else (2 / dl) * math.tan(dl / 2)
        h = (m2 - m1) / 2
        x += h * (math.sin(i1) * math.sin(a1) + math.sin(i2) * math.sin(a2)) * rf
        y += h * (math.sin(i1) * math.cos(a1) + math.sin(i2) * math.cos(a2)) * rf
        z -= h * (math.cos(i1) + math.cos(i2)) * rf
    return (x, y, z)

def compositos(tramos, longitud=2.0, minimo=1.0):
    """tramos: [(desde, hasta, ley)] -> [(desde, hasta, ley_ponderada)]; el último se guarda si mide >= minimo."""
    tramos = sorted(tramos)
    ini, fin = tramos[0][0], max(t[1] for t in tramos)
    out = []
    a = ini
    while a < fin - 1e-9:
        b = min(a + longitud, fin)
        if b - a < minimo - 1e-9:
            break
        s = l = 0.0
        for d, h, v in tramos:
            sol = max(0.0, min(b, h) - max(a, d))
            s += sol * v; l += sol
        out.append((round(a, 3), round(b, 3), round(s / l, 4) if l else 0.0))
        a = b
    return out

def resumen(ruta_collar, ruta_survey, ruta_assay, longitud=2.0):
    col = {c["id"]: c for c in leer_csv(ruta_collar)}
    sur, ass = {}, {}
    for s in leer_csv(ruta_survey):
        sur.setdefault(s["id"], []).append(s)
    for a in leer_csv(ruta_assay):
        ass.setdefault(a["id"], []).append((float(a["desde"]), float(a["hasta"]), float(a["cu"])))
    out = {}
    for i, c in col.items():
        comp = compositos(ass.get(i, []), longitud) if ass.get(i) else []
        fondo = desurvey(c, sur[i], float(c["profundidad"]))
        tot = sum(h - d for d, h, _ in comp)
        out[i] = {"fondo": [round(v, 2) for v in fondo], "n_compositos": len(comp),
                  "ley_media": round(sum((h - d) * v for d, h, v in comp) / tot, 4) if tot else 0.0,
                  "ley_max": max((v for _, _, v in comp), default=0.0)}
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--collar"); ap.add_argument("--survey"); ap.add_argument("--assay")
    ap.add_argument("--longitud", type=float, default=2.0); ap.add_argument("--salida")
    a = ap.parse_args()
    r = resumen(a.collar, a.survey, a.assay, a.longitud)
    open(a.salida, "w", encoding="utf-8").write(json.dumps(r, indent=1))
'''

D2_BUGGY = '''\
"""Utilidades de leyes y tonelajes de una explotación."""

def ley_media_ponderada(tramos):
    """tramos: lista de (longitud_m, densidad_t_m3, ley_pct). Media ponderada por masa (longitud*densidad)."""
    masa = sum(l * d for l, d, _ in tramos)
    return sum(l * g for l, _, g in tramos) / masa


def toneladas(volumen_m3, densidad_t_m3, humedad_pct=0.0):
    """Toneladas secas a partir del volumen y la densidad húmeda."""
    return volumen_m3 * densidad_t_m3 * (1 + humedad_pct / 100)


def tramos_sobre_corte(tramos, corte):
    """Devuelve los índices de los tramos cuya ley es mayor o igual que el corte."""
    return [i for i, (_, _, g) in enumerate(tramos[1:]) if g >= corte]


def metal_contenido_t(toneladas_mineral, ley_pct):
    """Toneladas de metal contenidas."""
    return toneladas_mineral * ley_pct / 100
'''

D2_TESTS = '''\
import leyes
T = [(2.0, 2.7, 1.2), (1.5, 2.9, 0.4), (3.0, 2.6, 2.1)]
def test_media():
    m = sum(l*d*g for l,d,g in T) / sum(l*d for l,d,_ in T)
    assert abs(leyes.ley_media_ponderada(T) - m) < 1e-9
def test_toneladas():
    assert abs(leyes.toneladas(1000, 2.5, 4) - 2500/1.04) < 1e-6
def test_corte():
    assert leyes.tramos_sobre_corte(T, 1.0) == [0, 2]
def test_metal():
    assert abs(leyes.metal_contenido_t(10000, 0.8) - 80) < 1e-9
'''

D3_PROYECTO = {
    "inventario/__init__.py": "",
    "inventario/modelo.py": '''\
from dataclasses import dataclass

@dataclass
class Muestra:
    id: str
    x: float
    y: float
    tipo: str      # "suelo", "roca" o "agua"
    valor: float   # concentración en mg/kg (o mg/L para agua)
''',
    "inventario/lector.py": '''\
import csv
from .modelo import Muestra

def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return [Muestra(r["id"], float(r["x"]), float(r["y"]), r["tipo"], float(r["valor"])) for r in csv.DictReader(f)]
''',
    "inventario/informes.py": '''\
from collections import defaultdict

def media_por_tipo(muestras):
    acc = defaultdict(list)
    for m in muestras:
        acc[m.tipo].append(m.valor)
    return {t: sum(v) / len(v) for t, v in acc.items()}
''',
    "tests_existentes.py": '''\
from inventario.lector import leer
from inventario.informes import media_por_tipo
def test_media():
    ms = leer("muestras.csv")
    r = media_por_tipo(ms)
    assert set(r) == {"suelo", "roca", "agua"}
    assert abs(r["agua"] - 0.6) < 1e-9
''',
    "muestras.csv": "id,x,y,tipo,valor\nM1,612100.5,4168200.0,suelo,45.0\nM2,612180.0,4168150.2,suelo,120.0\nM3,612300.0,4168400.0,roca,12.5\nM4,612050.0,4168020.0,agua,0.4\nM5,612400.0,4168500.0,agua,0.8\nM6,612250.0,4168300.0,suelo,310.0\n",
}

D3_TESTS_OCULTOS = '''\
import json, os, tempfile
from inventario.lector import leer
from inventario.informes import media_por_tipo
from inventario.exportar import a_geojson
def test_existente():
    assert abs(media_por_tipo(leer("muestras.csv"))["roca"] - 12.5) < 1e-9
def test_geojson_filtro():
    ms = leer("muestras.csv")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "s.geojson")
        n = a_geojson(ms, p, umbral={"suelo": 100.0})
        g = json.load(open(p, encoding="utf-8"))
    assert n == 2 and len(g["features"]) == 2
    ids = sorted(f["properties"]["id"] for f in g["features"])
    assert ids == ["M2", "M6"]
    f = [f for f in g["features"] if f["properties"]["id"] == "M2"][0]
    assert f["geometry"]["type"] == "Point" and f["geometry"]["coordinates"] == [612180.0, 4168150.2]
    assert f["properties"]["supera"] is True and f["properties"]["tipo"] == "suelo"
def test_geojson_sin_filtro():
    ms = leer("muestras.csv")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.geojson")
        n = a_geojson(ms, p)
        g = json.load(open(p, encoding="utf-8"))
    assert n == 6 and g["type"] == "FeatureCollection"
    assert g["crs"]["properties"]["name"].endswith("25830")
'''


def codigo():
    rnd = random.Random(3)
    d1 = D / "d1"
    d1.mkdir(parents=True, exist_ok=True)
    col = ["id,x,y,z,profundidad"]
    sur = ["id,prof,azimut,inclinacion"]
    ass = ["id,desde,hasta,cu"]
    for k in range(1, 5):
        i = f"DH-{k:02d}"
        prof = rnd.choice([60.0, 75.5, 90.0, 101.3])
        col.append(f"{i},{612500 + 150 * k},{4168600 + 90 * k},{420 + 3 * k},{prof}")
        inc, az = rnd.uniform(20, 35), rnd.uniform(0, 360)
        for m in range(0, int(prof) + 1, 30):
            sur.append(f"{i},{m},{round(az + rnd.uniform(-6, 6), 1)},{round(inc + rnd.uniform(-4, 4), 1)}")
        a = 0.0
        while a < prof - 0.01:
            b = min(prof, round(a + rnd.choice([0.8, 1.0, 1.5, 2.2, 3.0]), 2))
            ass.append(f"{i},{a},{b},{round(rnd.uniform(0.02, 3.5), 3)}")
            a = b
    (d1 / "collar.csv").write_text("\n".join(col) + "\n", encoding="utf-8")
    (d1 / "survey.csv").write_text("\n".join(sur) + "\n", encoding="utf-8")
    (d1 / "assay.csv").write_text("\n".join(ass) + "\n", encoding="utf-8")
    PRIV = pathlib.Path(r"C:\Temp\lmsb-venv\spec012_privado"); (PRIV / "referencias").mkdir(parents=True, exist_ok=True)
    (PRIV / "referencias" / "d1_sondeos_ref.py").write_text(D1_REF, encoding="utf-8")
    (D / "d1_formula.txt").write_text(D1_ENUNCIADO_FORMULA, encoding="utf-8")
    d2 = D / "d2"; d2.mkdir(exist_ok=True)
    (d2 / "leyes.py").write_text(D2_BUGGY, encoding="utf-8")
    (d2 / "test_leyes.py").write_text(D2_TESTS, encoding="utf-8")
    d3 = D / "d3"
    for rel, txt in D3_PROYECTO.items():
        p = d3 / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(txt, encoding="utf-8")
    (PRIV / "referencias" / "d3_tests_ocultos.py").write_text(D3_TESTS_OCULTOS, encoding="utf-8")
    # d4: CSV para el script PyQGIS; d5: puntos para la rutina LISP
    pts = [(f"P{k}", 612000 + rnd.uniform(0, 900), 4168000 + rnd.uniform(0, 700), round(rnd.uniform(380, 460), 2)) for k in range(1, 13)]
    (D / "d4_puntos.csv").write_text("nombre;este;norte;cota\n" + "".join(f"{n};{x:.2f};{y:.2f};{z}\n" for n, x, y, z in pts), encoding="utf-8")
    REF["D4"] = {"n": len(pts), "campos": ["nombre", "cota"]}
    import ezdxf
    vacio = ezdxf.new("R2010"); vacio.saveas(D / "vacio.dxf")
    d5 = ezdxf.new("R2010"); d5.layers.add("PUNTOS", color=1); m5 = d5.modelspace()
    p5 = [(round(rnd.uniform(0, 200), 3), round(rnd.uniform(0, 120), 3)) for _ in range(9)]
    for x, y in p5:
        m5.add_point((x, y), dxfattribs={"layer": "PUNTOS"})
    m5.add_circle((100, 60), 5, dxfattribs={"layer": "0"})  # distractor: no es un POINT
    d5.saveas(D / "d5_puntos.dxf")
    REF["D5"] = {"n": 9, "puntos": p5}


if __name__ == "__main__":
    sig(); dxf(); informe_largo(); codigo()
    (pathlib.Path(r"C:\Temp\lmsb-venv\spec012_privado") / "referencia.json").write_text(json.dumps(REF, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if k not in ("A8", "A4") else "...") for k, v in REF.items()}, ensure_ascii=False, indent=1)[:3000])
