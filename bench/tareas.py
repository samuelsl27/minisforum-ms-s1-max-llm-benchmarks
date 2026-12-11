"""Batería de tareas con puntuación automática (spec 010).

Cada tarea devuelve una nota 0..1. Categorías: razonamiento, codigo, extraccion,
instrucciones, conocimiento, herramientas. Las preguntas son propias (no salen de
ningún benchmark público) para evitar que el modelo las haya memorizado.
"""
from __future__ import annotations
import json, re, subprocess, sys, tempfile, os, time
import requests

API = "http://127.0.0.1:1234/v1/chat/completions"

# --------------------------------------------------------------------------- util
def last_number(txt: str):
    m = re.findall(r"RESPUESTA\s*[:=]\s*\**\s*([-+]?\d+(?:[.,]\d+)?)", txt, re.I)
    if not m:
        return None
    return float(m[-1].replace(",", "."))

def extract_code(txt: str):
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", txt, re.S)
    return max(blocks, key=len) if blocks else txt

def run_python_tests(code: str, tests: str, timeout=30):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.py")
        with open(p, "w", encoding="utf-8") as f:
            f.write(code + "\n\n" + tests)
        try:
            r = subprocess.run([sys.executable, "-I", p], capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return 0.0, "timeout"
        m = re.search(r"OK (\d+)/(\d+)", r.stdout)
        if m:
            return int(m.group(1)) / int(m.group(2)), r.stdout[-300:]
        return 0.0, (r.stdout + r.stderr)[-300:]

def extract_json(txt: str):
    m = re.search(r"```(?:json)?\s*\n(.*?)```", txt, re.S)
    cand = m.group(1) if m else txt
    i, j = cand.find("{"), cand.rfind("}")
    if i < 0 or j < 0:
        return None
    try:
        return json.loads(cand[i:j + 1])
    except Exception:
        return None

SUFIJO_NUM = "\n\nRazona lo necesario y termina con una línea exacta `RESPUESTA: <número>` (solo el número, con punto decimal)."

# --------------------------------------------------------------------------- tareas de texto
MATH = [
    ("m1_talud", "Un talud tiene 12 m de altura y su cara forma 35° con la horizontal. ¿Cuál es la proyección horizontal de la cara del talud, en metros, con dos decimales?", 17.14, 0.05),
    ("m2_acopio", "Un acopio cónico tiene 15 m de radio en la base y 8 m de altura. La densidad aparente del material es 1,8 t/m³. ¿Cuál es la masa del acopio en toneladas, con dos decimales?", 3392.92, 1.0),
    ("m3_flota", "Una pala carga 4 t por cazo y cada ciclo de cazo dura 35 s. Cada camión se llena con 28 t exactas. El viaje de ida y vuelta del camión (sin contar la carga) dura 18 min. ¿Cuántos camiones hacen falta como mínimo para que la pala no tenga que esperar nunca?", 6, 0.01),
    ("m4_darcy", "Un acuífero tiene permeabilidad K = 2·10⁻⁵ m/s, gradiente hidráulico 0,03 y sección de paso de 250 m². ¿Qué caudal circula, en m³/día, con dos decimales?", 12.96, 0.05),
    ("m5_dados", "Se lanzan dos dados de seis caras. ¿Cuál es la probabilidad de que la suma sea 10 o más? Da el resultado como número decimal con 4 decimales.", 0.1667, 0.0011),
]

CODE = [
    ("c1_rqd",
     "Escribe en Python la función `rqd(longitudes, longitud_total)` que calcule el RQD (%) de una maniobra de sondeo: suma de las longitudes de los trozos de testigo de 0,10 m o más, dividida por la longitud total de la maniobra, por 100, redondeado a 1 decimal. Si `longitud_total` es 0 devuelve 0.0. Devuelve solo el código en un bloque ```python.",
     """
cases=[(([0.12,0.05,0.30,0.10,0.08],1.5),34.7),(([],2.0),0.0),(([0.5,0.5],0),0.0),(([0.099,0.2],1.0),20.0),(([1.5],1.5),100.0)]
ok=0
for a,e in cases:
    try:
        ok+= abs(rqd(*a)-e)<1e-6
    except Exception: pass
print(f"OK {ok}/{len(cases)}")
"""),
    ("c2_intervalos",
     "Escribe en Python la función `fusionar(intervalos)` que reciba una lista de pares [inicio, fin] (desordenados, inicio<=fin) y devuelva la lista ordenada de intervalos fusionados, uniendo los que se solapan o se tocan (fin de uno == inicio de otro). Devuelve listas de dos elementos. Devuelve solo el código en un bloque ```python.",
     """
cases=[([[1,3],[2,6],[8,10],[15,18]],[[1,6],[8,10],[15,18]]),([[1,4],[4,5]],[[1,5]]),([],[]),([[5,7],[1,2]],[[1,2],[5,7]]),([[1,10],[2,3],[4,5]],[[1,10]]),([[0,0],[0,0]],[[0,0]])]
ok=0
for a,e in cases:
    try:
        ok+= [list(x) for x in fusionar(a)]==e
    except Exception: pass
print(f"OK {ok}/{len(cases)}")
"""),
    ("c3_dms",
     "Escribe en Python la función `dms_a_decimal(texto)` que convierta coordenadas como `37°36'12.5\"N` o `0°58'3\"W` a grados decimales (negativos para S y W), redondeados a 6 decimales. Acepta espacios opcionales entre las partes. Devuelve solo el código en un bloque ```python.",
     """
cases=[("37°36'12.5\\"N",37.603472),("0°58'3\\"W",-0.9675),("12° 0' 0\\" S",-12.0),("1°30'0\\"E",1.5),("89°59'59.99\\"N",89.999997)]
ok=0
for a,e in cases:
    try:
        ok+= abs(dms_a_decimal(a)-e)<1e-6
    except Exception: pass
print(f"OK {ok}/{len(cases)}")
"""),
]

TEXTO_SONDEO = """PARTE DE CAMPO — Sondeo S-7 (Proyecto Cantera Los Pinos)
Fecha: 14/03/2026. Sondista: J. Ruiz. Máquina Rolatec RL-48.
Se perforó a rotación con extracción continua de testigo hasta 32,40 m. De 0,00 a 2,10 m relleno antrópico;
de 2,10 a 9,80 m arcilla limosa marrón con nódulos de carbonatos; desde 9,80 m hasta el final, caliza
micrítica gris, muy fracturada hasta 14 m y sana por debajo. Se realizaron ensayos SPT a 3,0 m (N=12),
6,0 m (N=18) y 9,0 m (N=41). No se hizo SPT en la caliza. El nivel freático se midió a las 24 h a 7,35 m
de profundidad. Se tomaron 2 muestras inalteradas (MI-1 a 4,5 m y MI-2 a 7,5 m)."""

EXTRACT = ("e1_sondeo",
    "Extrae del siguiente parte de campo un JSON con exactamente estas claves: `sondeo` (texto), `profundidad_total_m` (número), `nivel_freatico_m` (número), `ensayos_spt_n` (lista de enteros, en orden de profundidad), `litologia_final` (texto breve), `muestras_inalteradas` (entero). Responde solo con el JSON.\n\n" + TEXTO_SONDEO)

def score_extract(txt):
    j = extract_json(txt)
    if not isinstance(j, dict):
        return 0.0, "json inválido"
    pts = 0
    pts += str(j.get("sondeo", "")).replace(" ", "").upper() in ("S-7", "S7")
    pts += _num(j.get("profundidad_total_m")) == 32.4
    pts += _num(j.get("nivel_freatico_m")) == 7.35
    pts += list(j.get("ensayos_spt_n") or []) == [12, 18, 41]
    pts += "caliza" in str(j.get("litologia_final", "")).lower()
    pts += _num(j.get("muestras_inalteradas")) == 2
    return pts / 6, json.dumps(j, ensure_ascii=False)[:300]

def _num(v):
    try:
        return round(float(str(v).replace(",", ".")), 3)
    except Exception:
        return None

FORMAT = [
    ("f1_vinetas", "Escribe exactamente 4 viñetas sobre medidas de seguridad en voladuras a cielo abierto. Cada viñeta debe empezar por '- ' y tener menos de 15 palabras. No escribas nada más: ni título, ni introducción, ni cierre."),
    ("f2_json", "Responde únicamente con un objeto JSON válido, sin bloque de código ni texto adicional, con las claves \"pais\" y \"capital\" para Portugal."),
]

def score_format(tid, txt):
    t = txt.strip()
    if tid == "f1_vinetas":
        lines = [l for l in t.splitlines() if l.strip()]
        ok_n = len(lines) == 4
        ok_b = all(l.startswith("- ") for l in lines)
        ok_w = all(len(l[2:].split()) < 15 for l in lines)
        return (ok_n + ok_b + ok_w) / 3, f"{len(lines)} líneas"
    if tid == "f2_json":
        try:
            j = json.loads(t)
            return (1.0 if str(j.get("capital", "")).lower() == "lisboa" and "portugal" in str(j.get("pais", "")).lower() else 0.5), t[:80]
        except Exception:
            return 0.0, t[:80]

KNOW = ("k1_geologia",
"""Responde a estas 6 preguntas de opción múltiple. Al final escribe una línea `RESPUESTAS: x,x,x,x,x,x` con las letras en orden.
1. ¿Qué mineral tiene dureza 7 en la escala de Mohs? a) feldespato potásico b) cuarzo c) topacio d) apatito
2. El criterio de rotura de Hoek-Brown generalizado se aplica sobre todo a: a) suelos granulares b) macizos rocosos c) hormigón armado d) suelos arcillosos saturados
3. Roca ígnea extrusiva de composición félsica: a) granito b) basalto c) riolita d) gabro
4. En el índice Q de Barton, el parámetro Jn representa: a) número de familias de juntas b) rugosidad de las juntas c) alteración de las juntas d) presencia de agua
5. La ley de corte (cut-off grade) es: a) la ley media del yacimiento b) la ley mínima para que un bloque se trate como mineral c) la ley máxima admitida por la planta d) la ley del estéril
6. En un ensayo Proctor se determina: a) la permeabilidad b) la humedad óptima y la densidad seca máxima c) la resistencia a compresión simple d) el límite líquido""",
    ["b", "b", "c", "a", "b", "b"])

def score_know(txt):
    m = re.findall(r"RESPUESTAS\s*:\s*\**\s*([a-dA-D](?:\s*,\s*[a-dA-D]){5})", txt)
    if not m:
        return 0.0, "sin línea RESPUESTAS"
    got = [x.strip().lower() for x in m[-1].split(",")]
    return sum(a == b for a, b in zip(got, KNOW[2])) / 6, ",".join(got)

# --------------------------------------------------------------------------- herramientas (API OpenAI)
TOOLS = [
    {"type": "function", "function": {"name": "obtener_tiempo", "description": "Devuelve el tiempo actual en una ciudad",
        "parameters": {"type": "object", "properties": {"ciudad": {"type": "string"}, "unidades": {"type": "string", "enum": ["celsius", "fahrenheit"]}}, "required": ["ciudad", "unidades"]}}},
    {"type": "function", "function": {"name": "buscar_sondeos", "description": "Busca sondeos de un proyecto por profundidad mínima en metros",
        "parameters": {"type": "object", "properties": {"proyecto": {"type": "string"}, "profundidad_min": {"type": "number"}}, "required": ["proyecto"]}}},
    {"type": "function", "function": {"name": "calcular_volumen", "description": "Calcula el volumen de un acopio cónico",
        "parameters": {"type": "object", "properties": {"radio_m": {"type": "number"}, "altura_m": {"type": "number"}}, "required": ["radio_m", "altura_m"]}}},
]

def chat_api(model_id, messages, sampling, tools=True, max_tokens=8192, timeout=1800):
    body = {"model": model_id, "messages": messages, "max_tokens": max_tokens, **sampling}
    if tools:
        body["tools"] = TOOLS
    t0 = time.time()
    r = requests.post(API, json=body, timeout=timeout)
    r.raise_for_status()
    return r.json(), round(time.time() - t0, 2)

def tool_tasks(model_id, sampling):
    res = []
    # t1: llamada simple con enum
    j, w = chat_api(model_id, [{"role": "user", "content": "¿Qué tiempo hace ahora en Cartagena? Dámelo en grados Celsius."}], sampling)
    msg = j["choices"][0]["message"]; calls = msg.get("tool_calls") or []
    s = 0.0
    if calls and calls[0]["function"]["name"] == "obtener_tiempo":
        a = json.loads(calls[0]["function"]["arguments"] or "{}")
        s = 0.5 + 0.25 * ("cartagena" in str(a.get("ciudad", "")).lower()) + 0.25 * (a.get("unidades") == "celsius")
    res.append(("t1_tiempo", s, w, j.get("usage", {}), str(calls)[:200]))
    # t2: elegir herramienta y argumento numérico
    j2, w2 = chat_api(model_id, [{"role": "user", "content": "Busca los sondeos del proyecto Mina Sur que tengan más de 50 m de profundidad."}], sampling)
    calls2 = j2["choices"][0]["message"].get("tool_calls") or []
    s2 = 0.0
    if calls2 and calls2[0]["function"]["name"] == "buscar_sondeos":
        a = json.loads(calls2[0]["function"]["arguments"] or "{}")
        s2 = 0.5 + 0.25 * ("mina sur" in str(a.get("proyecto", "")).lower()) + 0.25 * (_num(a.get("profundidad_min")) == 50)
    res.append(("t2_sondeos", s2, w2, j2.get("usage", {}), str(calls2)[:200]))
    # t3: usar el resultado de la herramienta
    if calls:
        msgs = [{"role": "user", "content": "¿Qué tiempo hace ahora en Cartagena? Dámelo en grados Celsius."},
                {"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls},
                {"role": "tool", "tool_call_id": calls[0].get("id", "0"), "content": json.dumps({"temperatura": 18.4, "estado": "nublado", "viento_kmh": 22})}]
        j3, w3 = chat_api(model_id, msgs, sampling)
        c3 = j3["choices"][0]["message"].get("content") or ""
        s3 = 0.5 * ("18" in c3) + 0.5 * ("nublad" in c3.lower())
        res.append(("t3_resultado", s3, w3, j3.get("usage", {}), c3[:200]))
    else:
        res.append(("t3_resultado", 0.0, 0, {}, "sin llamada previa"))
    # t4: no debe usar herramientas
    j4, w4 = chat_api(model_id, [{"role": "user", "content": "¿Cuánto es 17 por 3? Responde solo el número."}], sampling)
    m4 = j4["choices"][0]["message"]
    s4 = 1.0 if not m4.get("tool_calls") and "51" in (m4.get("content") or "") else 0.0
    res.append(("t4_sin_herramienta", s4, w4, j4.get("usage", {}), (m4.get("content") or "")[:100]))
    return res
