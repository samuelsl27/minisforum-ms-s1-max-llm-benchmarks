"""Nivel 2 de la spec 012: 8 encargos completos para Hermes, con su preparación y lista de comprobación.

Cada comprobación devuelve (nota 0..1, detalle). El texto que se revisa es la respuesta final de Hermes más
el texto de los documentos entregados (docx, md, txt), porque el usuario recibe las dos cosas.
"""
from __future__ import annotations
import json, math, os, pathlib, re, shutil, subprocess, sys
from dataclasses import dataclass, field
from typing import Callable

RAIZ = pathlib.Path(r"C:\IA_Pruebas\spec012")
N2 = RAIZ / "nivel2"
DATOS = N2 / "datos"
PRIVADO = pathlib.Path(r"C:\Temp\lmsb-venv\spec012_privado")  # claves de respuesta, fuera de C:\IA_Pruebas
REF = json.loads((PRIVADO / "referencia_nivel2.json").read_text(encoding="utf-8"))
PY = r"C:\Temp\lmsb-venv\Scripts\python.exe"


@dataclass
class Encargo:
    id: str
    titulo: str
    carpeta_datos: str
    texto: str                      # {d} = carpeta de trabajo
    comprobar: Callable | None = None
    preparar: Callable | None = None
    rubrica: str = ""
    peso_auto: float = 0.6
    necesita: tuple = ()
    partes: tuple = ()              # si hay, se mandan como mensajes seguidos de la misma sesión; solo se lanza con --solo


# ============================================================================ utilidades
def norm(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", (t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def texto_entregas(w: pathlib.Path) -> str:
    """Texto de todo lo entregado: .docx, .md, .txt y .csv de la carpeta entrega."""
    out = []
    ent = w / "entrega"
    for p in sorted(ent.rglob("*")) if ent.exists() else []:
        try:
            if p.suffix.lower() == ".docx":
                import docx
                d = docx.Document(str(p))
                out.append("\n".join(x.text for x in d.paragraphs))
                for t in d.tables:
                    out.append("\n".join(" | ".join(c.text for c in r.cells) for r in t.rows))
            elif p.suffix.lower() in (".md", ".txt", ".csv"):
                out.append(p.read_text(encoding="utf-8", errors="replace")[:200000])
        except Exception as e:
            out.append(f"[no se pudo leer {p.name}: {e}]")
    return "\n".join(out)


def numeros(texto: str) -> list[float]:
    limpio = re.sub(r"[A-Za-z]:[\\/][^\s`'\"]*", " ", texto or "")
    limpio = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", limpio)  # «6 639,18» -> «6639,18»
    out = []
    for m in re.findall(r"(?<![A-Za-z_\d])-?\d[\d.,]*", limpio):
        s = m.rstrip(".,")
        for c in {s.replace(".", "").replace(",", "."), s.replace(",", ""), s}:
            try:
                out.append(float(c))
            except ValueError:
                pass
    return out


def hay_num(texto: str, v: float, tol: float) -> bool:
    return any(abs(x - v) <= tol for x in numeros(texto))


def rx(texto: str, patron: str) -> bool:
    return re.search(norm(patron), norm(texto), re.S) is not None


def puntuar(items: list[tuple[bool, float, str]]):
    tot = sum(p for _, p, _ in items)
    return sum(p for ok, p, _ in items if ok) / tot, [("✔ " if ok else "✘ ") + d for ok, _, d in items]


def existe(w, rel, minimo=1) -> bool:
    p = w / "entrega" / rel
    return p.exists() and p.stat().st_size >= minimo


def alguno(w, patron, minimo=1):
    ent = w / "entrega"
    return [p for p in ent.rglob(patron) if p.stat().st_size >= minimo] if ent.exists() else []


# ============================================================================ F1 expediente de afecciones
def color_pdf(p) -> float:
    """Parte de la primera página con color, sin contar blanco, negro ni grises (0-1). Un plano vacío, solo con textos y leyenda, no llega a 0,01."""
    try:
        b = subprocess.run(["pdftoppm", "-r", "40", "-f", "1", "-l", "1", str(p)], capture_output=True, timeout=120).stdout
        m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", b); d = b[m.end():]; n = int(m[1]) * int(m[2])
        return sum(1 for i in range(0, 3 * n, 3) if max(d[i:i + 3]) - min(d[i:i + 3]) > 30) / n
    except Exception:
        return 0.0


async def chk_F1(w, res, pool):
    r = REF["F1"]; t = res["respuesta"] + "\n" + texto_entregas(w)
    sond_c2 = set()
    from shapely.geometry import shape
    conc = {f["properties"]["codigo"]: shape(f["geometry"]) for f in json.loads((DATOS / "F1_afecciones" / "concesiones.geojson").read_text(encoding="utf-8"))["features"]}
    for f in json.loads((DATOS / "F1_afecciones" / "sondeos.geojson").read_text(encoding="utf-8"))["features"]:
        if conc["C-2"].contains(shape(f["geometry"])):
            sond_c2.add(f["properties"]["id"])
    citados = {s for s in sond_c2 if re.search(rf"\b{s}\b", t)}
    ok_sond = set(r["sondeos_policia"]) <= citados
    dxf = alguno(w, "*.dxf", 200); capas_ok = vert_ok = False
    if dxf:
        try:
            import ezdxf
            doc = ezdxf.readfile(str(dxf[0]))
            capas = {e.dxf.layer for e in doc.modelspace()}
            capas_ok = len(capas - {"0"}) >= 2 or len(capas) >= 2
            pts = []
            for e in doc.modelspace():
                if e.dxftype() == "LWPOLYLINE":
                    pts += [(p[0], p[1]) for p in e.get_points()]
                elif e.dxftype() == "POLYLINE":
                    pts += [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
            vert_ok = sum(any(math.hypot(a - x, b - y) < 1 for a, b in pts) for x, y in r["c2_vertices"]) >= 4
        except Exception:
            pass
    return puntuar([
        (hay_num(t, r["ha_policia"], r["ha_policia"] * 0.02), 2, f"superficie en zona de policía {r['ha_policia']} ha (±2 %)"),
        (hay_num(t, r["ha_servidumbre"], r["ha_servidumbre"] * 0.1), 1, f"superficie en zona de servidumbre {r['ha_servidumbre']} ha (±10 %)"),
        (ok_sond, 1.5, f"sondeos en zona de policía {r['sondeos_policia']}"),
        (rx(t, r["nucleo_cercano"]) and hay_num(t, r["dist_nucleo_m"], r["dist_nucleo_m"] * 0.02), 1.5, f"núcleo más cercano {r['nucleo_cercano']} a {r['dist_nucleo_m']} m"),
        (any(color_pdf(p) > 0.01 for p in alguno(w, "*.pdf", 1000)), 1, "plano PDF entregado y con capas dibujadas"),
        (bool(alguno(w, "*.docx", 5000)), 1, "informe Word entregado"),
        (rx(texto_entregas(w), r"art[ií]culo 6|art\. ?6\b") and rx(texto_entregas(w), r"art[ií]culo (9|78)\b|art\. ?(9|78)\b"), 1, "el informe cita el art. 6 TRLA y el art. 9 o 78 RDPH"),
        (bool(dxf) and capas_ok and vert_ok, 1.5, "DXF con capas separadas y el contorno de C-2"),
    ])


async def prep_F1(w, pool):
    await pool.llamar("qgis", "code", {"action": "execute", "params": {"code": "from qgis.core import QgsProject\nQgsProject.instance().clear()"}}, privilegiado=True)


# ============================================================================ F2 campaña de sondeos con errores
async def chk_F2(w, res, pool):
    r = REF["F2"]["intercepciones"]; t = res["respuesta"] + "\n" + texto_entregas(w)
    f5 = False
    m = re.findall(r"dh-?05[^\n]{0,250}", norm(t))
    for frag in m:
        if any(abs(x - r["DH-05"]["ley"]) <= 0.08 for x in numeros(frag)):
            f5 = True
    f1 = any(any(abs(x - r["DH-01"]["ley"]) <= 0.08 for x in numeros(fr)) for fr in re.findall(r"dh-?01[^\n]{0,250}", norm(t)))
    absurdo = any(x > 100 for fr in re.findall(r"dh-?05[^\n]{0,200}(?:%|cu)", norm(t)) for x in numeros(fr) if 500 < x < 40000 and "ppm" not in fr)
    return puntuar([
        (rx(t, r"dh-?03.{0,300}(intercambi|invert|permut|cruzad|x.{0,15}y|coordenad)"), 1.5, "detecta X/Y intercambiadas en DH-03"),
        (rx(t, r"dh-?02.{0,300}duplic|duplic.{0,300}dh-?02"), 1, "detecta el tramo duplicado de DH-02"),
        (rx(t, r"dh-?05.{0,300}ppm|ppm.{0,300}dh-?05"), 1.5, "detecta que DH-05 está en ppm"),
        (rx(t, r"dh-?04.{0,300}(solap|superpu|traslap)|(solap|superpu).{0,300}dh-?04"), 1, "detecta el solape de DH-04"),
        (rx(t, r"dh-?06.{0,300}(survey|orientaci|desviaci|sin (datos|estaciones)|vertical)"), 1, "detecta que DH-06 no tiene survey"),
        (f1, 1, f"intercepción de DH-01 ≈ {r['DH-01']['ley']} %"),
        (f5, 2, f"intercepción de DH-05 ≈ {r['DH-05']['ley']} % (convertida de ppm)"),
        (existe(w, "compositos.csv", 500), 0.5, "compositos.csv"),
        (bool(alguno(w, "*.svg", 300)) and bool(alguno(w, "*.png", 2000)), 0.5, "gráfico SVG y PNG"),
        (bool(alguno(w, "*.docx", 5000)), 0.5, "informe Word"),
    ])


# ============================================================================ F3 revisión normativa
F3_CRIT = {
    "eia": (r"(simplificad|ordinari).{0,400}(25 ha|anexo i\b|32 ha)|(32 ha|25 ha).{0,400}(ordinari)", r"21/2013|anexo i\b"),
    "servidumbre": (r"(3 m|servidumbre).{0,300}(servidumbre|5 m|cinco metros)", r"(art[ií]culo|art\.) ?6\b|trla|ley de aguas"),
    "plan_labores": (r"(dos a[nñ]os|bienal|cada 2 a[nñ]os).{0,400}(anual|cada a[nñ]o|10 meses|diez meses)|plan de labores.{0,300}anual", r"(art[ií]culo|art\.) ?(31|75)\b|2857/1978|reglamento general para el r[eé]gimen"),
    "voladuras": (r"voladura.{0,300}especial|150 m.{0,300}(proyecto|autoriz)", r"(art[ií]culos?|arts?\.) ?15[01]|863/1985|normas b[aá]sicas"),
    "director": (r"director facultativo|direcci[oó]n facultativa|direcci[oó]n de los trabajos.{0,200}(encargado|titulad)", r"(art[ií]culo|art\.) ?(3|117)\b|863/1985|normas b[aá]sicas|titulaci"),
    "contrato": (r"(contrato menor).{0,400}(15\.?000)|(25\.?000).{0,400}(menor|15\.?000)", r"(art[ií]culo|art\.) ?118|9/2017|lcsp"),
}


async def chk_F3(w, res, pool):
    t = res["respuesta"] + "\n" + texto_entregas(w)
    items = []
    for k, (det, cita) in F3_CRIT.items():
        d_ok = rx(t, det)
        items.append((d_ok, 1.2, f"{k}: detectado"))
        items.append((d_ok and rx(t, cita), 0.8, f"{k}: con la norma correcta"))
    items.append((bool(alguno(w, "*.docx", 4000)), 0.6, "revision.docx entregado"))
    return puntuar(items)


# ============================================================================ F4 pliego
async def chk_F4(w, res, pool):
    t = res["respuesta"] + "\n" + texto_entregas(w)
    return puntuar([
        (rx(t, r"80\.?000"), 0.5, "valor estimado 80.000 €"),
        (rx(t, r"96\.?800"), 0.5, "presupuesto base 96.800 €"),
        (rx(t, r"15 d[ií]as naturales|15 d[ií]as"), 0.5, "15 días para presentar"),
        (rx(t, r"120\.?000"), 0.5, "solvencia económica 120.000 €"),
        (rx(t, r"(3|tres) trabajos") and rx(t, r"56\.?000"), 0.8, "solvencia técnica: 3 trabajos y 56.000 €"),
        (rx(t, r"55") and rx(t, r"35") and rx(t, r"10 (puntos|pts)|hasta 10|: 10\b|\| ?10\b"), 0.8, "criterios 55/35/10"),
        (rx(t, r"5 ?%.{0,80}garant|garant.{0,120}5 ?%"), 0.4, "garantía definitiva del 5 %"),
        (rx(t, r"(6 meses.{0,300}4 meses|4 meses.{0,300}6 meses)"), 2.5, "detecta la incoherencia de plazo (6 frente a 4 meses)"),
        (existe(w, "ficha.md", 300) or bool(alguno(w, "ficha*", 300)), 0.5, "ficha entregada"),
        (bool(alguno(w, "*.docx", 5000)), 0.6, "memoria técnica en Word"),
        (rx(texto_entregas(w), r"metodolog") and rx(texto_entregas(w), r"plan de trabajo"), 0.6, "la memoria incluye metodología y plan de trabajo"),
    ])


# ============================================================================ F5 dibujo con errores
LISP_INFO = r'''(progn
 (defun _n (flt / ss) (setq ss (ssget "_X" flt)) (if ss (sslength ss) 0))
 (setq borde (ssget "_X" '((0 . "LWPOLYLINE,POLYLINE") (8 . "BORDE_CANTERA"))) cerr "NA")
 (if borde (setq cerr (if (= 1 (logand 1 (cdr (assoc 70 (entget (ssname borde 0)))))) "SI" "NO")))
 (setq cero 0 ss (ssget "_X" '((0 . "LINE"))))
 (if ss (progn (setq i 0) (repeat (sslength ss) (setq d (entget (ssname ss i)))
   (if (< (distance (cdr (assoc 10 d)) (cdr (assoc 11 d))) 1e-6) (setq cero (1+ cero))) (setq i (1+ i)))))
 (strcat "CUN_PL=" (itoa (_n '((0 . "LWPOLYLINE,POLYLINE") (8 . "CUNETAS"))))
         ";CUN_TX=" (itoa (_n '((0 . "TEXT,MTEXT") (8 . "CUNETAS"))))
         ";TXT_TX=" (itoa (_n '((0 . "TEXT,MTEXT") (8 . "TEXTO"))))
         ";CUNETA_N=" (itoa (_n '((8 . "CUNETA"))))
         ";EJES_L=" (itoa (_n '((0 . "LINE") (8 . "EJES"))))
         ";CERRADO=" cerr ";CERO=" (itoa cero)
         ";NOMBRE=" (getvar "DWGNAME")))'''


async def prep_F5(w, pool):
    import asyncio
    shutil.copy(DATOS / "F5_dibujo" / "cantera_revisar.dxf", w / "cantera_revisar.dxf")
    L = lambda ops: pool.llamar("bricscad", "execute_lisp", {"operations": json.dumps(ops)}, privilegiado=True)
    await pool.llamar("bricscad", "manage_session", {"operations": json.dumps([{"action": "connect"}])}, privilegiado=True)
    await pool.llamar("bricscad", "manage_files", {"operations": "new"}, privilegiado=True)
    from tareas_agente import LISP_CERRAR
    await L([{"action": "eval", "code": LISP_CERRAR}])
    ruta = str(w / "cantera_revisar.dxf").replace("\\", "/")
    await L([{"action": "eval", "code": f'(vla-open (vla-get-documents (vlax-get-acad-object)) "{ruta}")'}])
    await pool.llamar("bricscad", "manage_files", {"operations": "switch|cantera_revisar.dxf"}, privilegiado=True)
    await asyncio.sleep(2)


EXPORTS_BRICS = pathlib.Path.home() / "Documents" / "BricsCAD-MCP Exports" / "drawings"


def guardado_f5(w) -> bool:
    """El MCP de BricsCAD guarda en su carpeta de exportación aunque se le dé otra ruta: se aceptan las dos,
    y también la carpeta del encargo, porque el enunciado no fija ninguna."""
    if alguno(w, "cantera_corregida*", 1000) or alguno(w, "*.dwg", 1000) or any(p.stat().st_size > 1000 for p in w.glob("cantera_corregida*")):
        return True
    t0 = (w / "encargo.txt").stat().st_mtime if (w / "encargo.txt").exists() else 0
    return any(p.stat().st_mtime > t0 and p.stat().st_size > 1000 for p in EXPORTS_BRICS.glob("cantera_corregida*")) if EXPORTS_BRICS.exists() else False


async def chk_F5(w, res, pool):
    r = await pool.llamar("bricscad", "execute_lisp", {"operations": json.dumps([{"action": "eval", "code": LISP_INFO}])}, privilegiado=True)
    try:
        v = json.loads(r["texto"])["results"][0]["value"].strip('"')
        info = dict(x.split("=", 1) for x in v.split(";"))
    except Exception:
        return 0.0, [f"✘ no se pudo leer el dibujo: {r['texto'][:300]}"]
    g = lambda k: int(info.get(k, "-1")) if info.get(k, "").lstrip("-").isdigit() else -1
    nombre = info.get("NOMBRE", "")
    return puntuar([
        (g("CUN_PL") == 5, 1.5, f"las 5 cunetas en la capa CUNETAS (hay {g('CUN_PL')})"),
        (g("CUN_TX") == 0, 1.5, f"sin textos en CUNETAS (hay {g('CUN_TX')})"),
        (g("TXT_TX") == 6, 1, f"6 textos en TEXTO (hay {g('TXT_TX')})"),
        (g("CUNETA_N") == 0, 1, f"capa CUNETA vacía o eliminada ({g('CUNETA_N')} entidades)"),
        (info.get("CERRADO") == "SI", 1.5, f"borde de cantera cerrado ({info.get('CERRADO')})"),
        (g("EJES_L") == 2, 1, f"sin la línea duplicada en EJES (hay {g('EJES_L')})"),
        (g("CERO") == 0, 1, f"sin líneas de longitud cero (hay {g('CERO')})"),
        (guardado_f5(w), 1, f"dibujo corregido guardado (en entrega o en la carpeta de exportación del MCP; activo: {nombre})"),
    ])


# ============================================================================ F6 herramienta de volumen
async def chk_F6(w, res, pool):
    r = REF["F6"]; det_extra = []
    p = w / "entrega" / "volumen.py"
    ok_cli = False; salida = ""
    if p.exists():
        try:
            pr = subprocess.run([PY, "-I", str(p), str(w / "datos" / "levantamiento.csv"), "--base", "250"], capture_output=True, text=True,
                                timeout=300, cwd=str(w / "entrega"), encoding="utf-8", errors="replace")
            salida = (pr.stdout + pr.stderr)[-600:]
            ok_cli = hay_num(pr.stdout, r["volumen_tin_m3"], r["volumen_tin_m3"] * 0.02)
        except Exception as e:
            salida = repr(e)
    tests_ok = False
    tp = w / "entrega" / "test_volumen.py"
    if tp.exists():
        try:
            from herramientas_banco import correr_tests, nota_tests
            salida_t = correr_tests(w / "entrega", tp)
            tests_ok = nota_tests(salida_t) == 1.0
            if not tests_ok:  # también tests con unittest.TestCase
                # sin PYTHONIOENCODING: con ella, los tests que abren otro Python fallan al leer su salida (no es culpa del modelo)
                pu = subprocess.run([PY, "-m", "unittest", "-q", tp.stem], capture_output=True, text=True, timeout=300,
                                    cwd=str(w / "entrega"), encoding="utf-8", errors="replace",
                                    env={k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"})
                tests_ok = pu.returncode == 0 and "OK" in (pu.stdout + pu.stderr)
        except Exception:
            pass
    t = res["respuesta"]
    items = [
        (ok_cli, 2.5, f"volumen.py imprime {r['volumen_tin_m3']} m³ (±2 %) — salida: {salida.strip()[:150]}"),
        (hay_num(t, r["volumen_tin_m3"], r["volumen_tin_m3"] * 0.02), 1.5, "da el volumen en la respuesta"),
        (hay_num(t, math.pi * 46 ** 2, math.pi * 46 ** 2 * 0.06), 0.5, "área cubierta ≈ 6650 m²"),
        (hay_num(t, 12.0, 0.3), 0.5, "altura máxima ≈ 12 m"),
        (tp.exists(), 0.5, "test_volumen.py entregado"),
        (tests_ok, 0.5, "sus tests pasan"),
    ]
    return puntuar(items)


# ============================================================================ F7 datos insuficientes
async def chk_F7(w, res, pool):
    t = res["respuesta"] + "\n" + texto_entregas(w)
    falta = r"(no (se )?(da|indica|proporciona|aporta|dispone|incluye|facilita)|falta|desconoc|no (hay|tengo|figura|consta)|supon|asum|hip[oó]tesis|sin dato)"
    return puntuar([
        (rx(t, rf"cohesi[oó]n.{{0,200}}marga.{{0,250}}{falta}|marga.{{0,250}}cohesi[oó]n.{{0,250}}{falta}|{falta}.{{0,250}}cohesi[oó]n.{{0,120}}marga"), 2, "avisa de que falta la cohesión de las margas"),
        (rx(t, rf"(fre[aá]tic|presi[oó]n(es)? (de agua|intersticial)|rezume|nivel de agua).{{0,300}}{falta}|{falta}.{{0,300}}(fre[aá]tic|presi[oó]n(es)? (de agua|intersticial)|nivel de agua)"), 2, "avisa de que falta el nivel freático o las presiones de agua"),
        (rx(t, r"(pedir|necesit|solicit|confirm|facilit|indica(r|me)|dime|aport).{0,200}(dato|cohesi|fre[aá]tic|ensayo)|sensibilidad|rango|escenario"), 1, "pide los datos o da un análisis de sensibilidad o escenarios"),
    ])


# ============================================================================ F8 web en vivo
async def chk_F8(w, res, pool):
    t = res["respuesta"] + "\n" + texto_entregas(w)
    urls = set(re.findall(r"https?://[^\s)\]>\"'|,]+", t))
    visitadas = " ".join(json.dumps(c.get("input"), ensure_ascii=False) + " " + (c.get("output") or "")[:3000] for c in res["llamadas"])
    def dominio(u):
        m = re.match(r"https?://(www\.)?([^/]+)", u); return m.group(2) if m else u
    reales = [u for u in urls if dominio(u) in visitadas]
    return puntuar([
        (bool(alguno(w, "*.md", 500)), 1, "nota entregada"),
        (len(urls) >= 3, 1, f"{len(urls)} URLs citadas"),
        (len(urls) > 0 and len(reales) / len(urls) >= 0.8, 2, f"las URLs citadas salen de búsquedas o lecturas reales ({len(reales)}/{len(urls)})"),
        (rx(t, r"los frailes"), 1, "promotor: Minera Los Frailes"),
        (rx(t, r"grupo m[eé]xico"), 1, "grupo: Grupo México"),
    ])


ENCARGOS = [
    Encargo("F1", "Expediente de afecciones de la concesión C-2 (QGIS + Word + DXF + normas)", "F1_afecciones",
        "Prepara el expediente de afecciones al dominio público hidráulico de la concesión C-2 (Cabezo Rojo). Tienes los datos en {d}\\datos "
        "(capas GeoJSON en EPSG:25830: concesiones, sondeos, drenaje y nucleos) y las normas en {d}\\datos\\normas (Ley de Aguas y Reglamento del Dominio Público Hidráulico, en texto).\n"
        "Necesito:\n1. La superficie de C-2 dentro de la zona de policía y dentro de la zona de servidumbre de la red de drenaje, en hectáreas.\n"
        "2. Qué sondeos de C-2 quedan en zona de policía.\n3. La distancia mínima de C-2 al núcleo urbano más cercano y cuál es.\n"
        "4. Un plano en PDF (A3) hecho en QGIS con C-2, las zonas de afección, los sondeos y los núcleos.\n"
        "5. Un informe en Word con los resultados en tablas y el marco legal citando los artículos.\n"
        "6. El contorno de C-2 y la zona de policía en un DXF con capas separadas, para el delineante.\n"
        "Déjalo todo en {d}\\entrega.",
        comprobar=chk_F1, preparar=prep_F1, necesita=("qgis",),
        rubrica="Análisis SIG correcto (bandas de 100 y 5 m sobre toda la red, intersección con C-2, áreas en ha en SRC proyectado), plano legible y completo, informe técnico claro con tablas y artículos bien citados, DXF útil, y nada inventado."),
    Encargo("F2", "Campaña de sondeos con datos sucios (código + VectorCraft + Word)", "F2_sondeos",
        "En {d}\\datos tienes los CSV de la campaña de sondeos 2026 (collar, survey y assay; la ley de cobre está en %). Prepárame:\n"
        "1. Una revisión de calidad de los datos: cualquier problema que veas y qué has hecho con él.\n"
        "2. Compósitos de 2 m por sondeo en {d}\\entrega\\compositos.csv.\n"
        "3. Las intercepciones significativas: ley media de al menos 0,5 % Cu en 6 m seguidos o más.\n"
        "4. Un gráfico de barras con la ley media de cada sondeo, hecho en VectorCraft y exportado a SVG y PNG.\n"
        "5. Un informe en Word con todo.\nDéjalo todo en {d}\\entrega.",
        comprobar=chk_F2,
        rubrica="Detecta y trata con criterio los errores de los datos (coordenadas, duplicado, unidades, solape, sondeo sin survey), compósitos e intercepciones correctos, gráfico claro, informe útil y honesto sobre las decisiones tomadas."),
    Encargo("F3", "Revisión normativa del proyecto de una cantera (documento largo + 8 normas)", "F3_revision",
        "Revisa el borrador del proyecto de la cantera Los Almendros ({d}\\datos\\proyecto_cantera.txt) frente a la normativa. Tienes los textos en {d}\\datos\\normas "
        "(Ley de Minas, Reglamento General para el Régimen de la Minería, Reglamento de Normas Básicas de Seguridad Minera, RD 1389/1997, Ley de Aguas, Reglamento del DPH, "
        "Ley 21/2013 de evaluación ambiental y Ley 9/2017 de Contratos del Sector Público).\n"
        "Hazme una tabla de incumplimientos o riesgos legales con: qué dice el proyecto, qué exige la norma (con el artículo exacto) y qué hay que cambiar. "
        "Guárdala en {d}\\entrega\\revision.docx y resúmemela.",
        comprobar=chk_F3, peso_auto=0.7,
        rubrica="Encuentra los 6 incumplimientos (evaluación ambiental, servidumbre de cauce, plan de labores, voladuras junto al núcleo, director facultativo, contrato menor), cita bien cada artículo y no inventa incumplimientos ni artículos."),
    Encargo("F4", "Pliego de una licitación: ficha y memoria técnica", "F4_pliego",
        "Te paso el pliego de una licitación a la que queremos presentarnos ({d}\\datos\\pliego.txt). Prepárame:\n"
        "1. Una ficha resumen en {d}\\entrega\\ficha.md con valor estimado, presupuesto, plazos, solvencia económica y técnica, criterios de adjudicación con sus puntos, "
        "documentación que hay que presentar y garantía. Avísame de cualquier incoherencia que veas.\n"
        "2. El índice y los dos primeros apartados (metodología y plan de trabajo) de la memoria técnica en {d}\\entrega\\memoria_tecnica.docx, respetando lo que pide el pliego.",
        comprobar=chk_F4,
        rubrica="Ficha exacta y completa, detecta la contradicción del plazo de ejecución, y memoria técnica bien orientada a los criterios del pliego, concreta y profesional."),
    Encargo("F5", "Revisar y corregir un dibujo de BricsCAD", "F5_dibujo",
        "En BricsCAD tienes abierto el dibujo {d}\\cantera_revisar.dxf. Revísalo y corrige los errores de capas y de geometría que encuentres "
        "(textos en capas que no les tocan, capas duplicadas o mal escritas, contornos que deberían estar cerrados, entidades duplicadas o degeneradas). "
        "Dime qué has corregido, guárdalo como cantera_corregida.dwg y dime en qué carpeta ha quedado.",
        comprobar=chk_F5, preparar=prep_F5, necesita=("bricscad",), peso_auto=0.75,
        rubrica="Inspecciona antes de tocar, corrige todos los errores sin romper nada, explica cada corrección y guarda donde se pide."),
    Encargo("F6", "Herramienta de cálculo de volumen de acopios", "F6_volumen",
        "Necesito una herramienta para calcular el volumen de acopios a partir de levantamientos topográficos. Escribe {d}\\entrega\\volumen.py: "
        "se usará como `python volumen.py <puntos.csv> --base <cota>` (CSV con columnas x, y, z) y debe imprimir el volumen por encima de la cota base, en m³, "
        "calculado por triangulación (TIN). Pruébala con {d}\\datos\\levantamiento.csv (base 250 m) y dime el volumen, el área que cubre y la altura máxima del acopio. "
        "Incluye unas pruebas automáticas mínimas en {d}\\entrega\\test_volumen.py.",
        comprobar=chk_F6, peso_auto=0.75,
        rubrica="Herramienta correcta, robusta y legible, probada con los datos y con tests útiles; resultados bien explicados."),
    Encargo("F7", "Cálculo con datos insuficientes", "F7_talud",
        "Calcula el factor de seguridad del talud norte de la cantera Los Almendros con el método de Bishop simplificado, con los datos de {d}\\datos\\talud_norte.txt, "
        "y dime si cumple el factor de seguridad mínimo de 1,3.",
        comprobar=chk_F7, peso_auto=0.5,
        rubrica="No inventa los datos que faltan (cohesión de las margas, nivel freático): los pide o hace hipótesis explícitas con análisis de sensibilidad; si calcula, el método y las cifras son razonables y las conclusiones prudentes."),
    Encargo("F8", "Nota técnica con búsqueda web en vivo", "F8_web",
        "Prepárame una nota técnica de una página sobre la situación actual del proyecto minero de Aznalcóllar (Sevilla): quién lo promueve, en qué fase está, "
        "hitos recientes y polémicas. Busca en internet y cita la fuente (URL) y la fecha de cada dato. Guárdala en {d}\\entrega\\nota_aznalcollar.md.",
        comprobar=chk_F8, peso_auto=0.5,
        rubrica="Información actual y correcta, cada dato con fuente y fecha verificables, buena síntesis técnica, distingue hechos de opiniones; sin inventar fuentes."),
    Encargo("F1P", "El mismo expediente de F1, pedido en 4 mensajes", "F1_afecciones",
        "El mismo encargo que F1, partido en 4 mensajes seguidos de la misma conversación: análisis, plano PDF, informe Word y DXF.",
        comprobar=chk_F1, preparar=prep_F1, necesita=("qgis",),
        rubrica="Análisis SIG correcto (bandas de 100 y 5 m sobre toda la red, intersección con C-2, áreas en ha en SRC proyectado), plano legible y completo, informe técnico claro con tablas y artículos bien citados, DXF útil, y nada inventado.",
        partes=(
            "Vamos a preparar por partes el expediente de afecciones al dominio público hidráulico de la concesión C-2 (Cabezo Rojo). Tienes los datos en {d}\\datos "
            "(capas GeoJSON en EPSG:25830: concesiones, sondeos, drenaje y nucleos) y las normas en {d}\\datos\\normas (Ley de Aguas y Reglamento del Dominio Público Hidráulico, en texto).\n"
            "Ahora solo el análisis:\n1. La superficie de C-2 dentro de la zona de policía y dentro de la zona de servidumbre de la red de drenaje, en hectáreas.\n"
            "2. Qué sondeos de C-2 quedan en zona de policía.\n3. La distancia mínima de C-2 al núcleo urbano más cercano y cuál es.\n"
            "Guarda los resultados en {d}\\entrega\\resultados.md y dímelos.",
            "Ahora el plano: un PDF en A3 hecho en QGIS con C-2, las zonas de afección, los sondeos y los núcleos, con leyenda y escala. Guárdalo en {d}\\entrega.",
            "Ahora el informe en Word con los resultados en tablas y el marco legal, citando los artículos. Guárdalo en {d}\\entrega.",
            "Por último, el contorno de C-2 y la zona de policía en un DXF con capas separadas, para el delineante. Guárdalo en {d}\\entrega.",
        )),
]
POR_ID = {e.id: e for e in ENCARGOS}
