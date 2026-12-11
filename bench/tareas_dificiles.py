"""Batería DIFÍCIL (spec 010). La batería normal (tareas.py) se quedó corta: Qwen4 sacó 1,0.

Categorías: razonamiento (6), codigo (3), contexto_largo (3, sobre un documento de unos 25K tokens),
agente (2, varias herramientas encadenadas), instrucciones (1, con restricciones múltiples).
Las soluciones de referencia se calculan aquí mismo o se comprobaron con Python el 2026-12-10.
"""
from __future__ import annotations
import json, random, re
import tareas
from tareas import chat_api, last_number, run_python_tests, extract_code, _num

SUF = tareas.SUFIJO_NUM

MATH = [
    ("h1_talud_infinito", "Talud infinito con flujo de agua paralelo a la superficie. Datos: c' = 5 kPa, φ' = 30°, γ = 19 kN/m³, γw = 9,81 kN/m³, profundidad de la superficie de rotura z = 4 m, ángulo del talud β = 25°, y el nivel freático está a media profundidad (m = 0,5, fracción saturada de z). Calcula el factor de seguridad con 3 decimales.", 1.090, 0.006),
    ("h2_disponibilidad", "Una planta tiene 3 cribas en paralelo y funciona si al menos 2 de las 3 están operativas; cada criba tiene una disponibilidad de 0,90, independiente. Detrás hay un molino en serie con disponibilidad 0,95. ¿Cuál es la disponibilidad del sistema? Da 4 decimales.", 0.9234, 0.0006),
    ("h3_mezcla", "Hay que preparar 1000 t de mezcla con una ley exacta de 1,6 % Cu. Se usan exactamente 300 t del acopio C (1,5 % Cu) y el resto se completa con los acopios A (2,4 % Cu) y B (0,9 % Cu). ¿Cuántas toneladas de A hacen falta? Dos decimales.", 346.67, 0.05),
    ("h4_hoek_brown", "Criterio de Hoek-Brown generalizado (edición 2002): macizo con GSI = 55, mi = 10 y factor de alteración D = 0. Calcula mb con 3 decimales.", 2.005, 0.003),
    ("h5_combinatoria", "¿Cuántos números naturales de 5 cifras tienen sus dígitos estrictamente crecientes de izquierda a derecha?", 126, 0.01),
    ("h6_calendario", "Se dispara una voladura cada 3 días. La primera es el lunes 2 de marzo de 2026. ¿En qué fecha cae la voladura número 20? Da la fecha como un número con formato AAAAMMDD.", 20260428, 0.01),
]

CODE = [
    ("hc1_desurvey",
     "Escribe en Python la función `desurvey(estaciones, collar)` que calcule por el método de **mínima curvatura** la posición del final de un sondeo. "
     "`estaciones` es una lista ordenada de tuplas (profundidad_m, inclinacion_grados, azimut_grados), donde la inclinación se mide desde la vertical hacia abajo (0 = vertical descendente) y el azimut desde el norte en sentido horario. "
     "`collar` es (x_este, y_norte, z_cota) de la boca. Devuelve (x, y, z) de la última estación redondeados a 3 decimales; z disminuye al profundizar. Devuelve solo el código en un bloque ```python.",
     """
cases=[(([(0,0,0),(100,0,0)],(0,0,0)),(0.0,0.0,-100.0)),
(([(0,30,90),(50,30,90)],(1000,2000,300)),(1025.0,2000.0,256.699)),
(([(0,10,45),(30,15,50),(80,25,60),(150,40,75)],(500,500,250)),(553.76,527.124,114.82)),
(([(0,20,350),(60,22,10)],(0,0,100)),(0.17,21.202,43.916))]
ok=0
for a,e in cases:
    try:
        r=desurvey(*a); ok+= all(abs(u-v)<0.002 for u,v in zip(r,e))
    except Exception: pass
print(f"OK {ok}/{len(cases)}")
"""),
    ("hc2_composito",
     "Escribe en Python la función `compositos(muestras, ley_corte, long_min)`. `muestras` es una lista de tuplas (desde, hasta, ley) ordenadas y contiguas a lo largo de un sondeo. "
     "Une las muestras consecutivas cuya ley sea >= ley_corte en un mismo tramo; descarta los tramos de longitud < long_min. "
     "Devuelve una lista de tuplas (desde, hasta, ley_media_ponderada_por_longitud redondeada a 3 decimales). Devuelve solo el código en un bloque ```python.",
     """
m=[(0,2,0.1),(2,3,1.2),(3,5,0.8),(5,6,0.2),(6,6.5,2.0),(6.5,9,0.5),(9,10,0.49)]
cases=[((m,0.5,1.0),[(2,5,0.933),(6,9,0.75)]),((m,0.5,4.0),[]),((m,1.0,0.5),[(2,3,1.2),(6,6.5,2.0)]),(([],0.5,1),[]),(([(0,1,0.5)],0.5,1),[(0,1,0.5)])]
ok=0
for a,e in cases:
    try:
        r=[tuple(round(float(v),3) for v in t) for t in compositos(*a)]; ok+= r==[tuple(float(v) for v in t) for t in e]
    except Exception: pass
print(f"OK {ok}/{len(cases)}")
"""),
    ("hc3_calculadora",
     "Escribe en Python la función `evaluar(expr)` que evalúe una expresión aritmética en texto con números decimales, + - * /, paréntesis y menos unario (p. ej. `-(2+3)*-4`), respetando la precedencia habitual. No uses eval, exec ni librerías de análisis. Devuelve un float. Devuelve solo el código en un bloque ```python.",
     """
cases=[("1+2*3",7.0),("(1+2)*3",9.0),("-(2+3)*-4",20.0),("10/4-1.5",1.0),("2*(3+(4-1))/3",4.0),("--3",3.0),(" 7 - 2 - 1 ",4.0),("8/2/2",2.0)]
ok=0
import re as _re
src=open(__file__,encoding='utf-8').read().split('cases=')[0]
if _re.search(r'(?<![\\w.])(eval|exec)\\s*\\(', src): print("OK 0/8 (usa eval/exec)")
else:
    for a,e in cases:
        try: ok+= abs(evaluar(a)-e)<1e-9
        except Exception: pass
    print(f"OK {ok}/{len(cases)}")
"""),
]

# --------------------------------------------------------------------------- contexto largo
SECT = ["Norte", "Sur", "Este", "Oeste", "Centro"]
LITO = ["caliza", "dolomía", "marga", "arenisca", "yeso", "granito"]

def documento(seed=2026, n=650):
    rnd = random.Random(seed)
    rows, lines = [], []
    for i in range(n):
        r = {"codigo": f"S-{1000 + i}", "sector": rnd.choice(SECT), "lito": rnd.choice(LITO),
             "prof": round(rnd.uniform(20, 160), 1), "rqd": rnd.randint(10, 99), "nf": round(rnd.uniform(2, 40), 1)}
        rows.append(r)
        lines.append(f"Registro {i + 1}: el sondeo {r['codigo']}, situado en el sector {r['sector']}, alcanzó {str(r['prof']).replace('.', ',')} m de profundidad; "
                     f"la litología dominante es {r['lito']}, el RQD medio es {r['rqd']} % y el nivel freático se midió a {str(r['nf']).replace('.', ',')} m.")
    return rows, "\n".join(lines)

def preguntas_largas():
    rows, doc = documento()
    norte80 = max((r for r in rows if r["sector"] == "Norte" and r["prof"] > 80), key=lambda r: (r["rqd"], r["prof"]))
    n_yeso_sur = sum(1 for r in rows if r["sector"] == "Sur" and r["lito"] == "yeso")
    suma_este_caliza = round(sum(r["prof"] for r in rows if r["sector"] == "Este" and r["lito"] == "caliza"), 1)
    intro = "A continuación tienes el registro completo de sondeos de una campaña. Léelo y responde a la pregunta del final.\n\n"
    return [
        ("l1_max_rqd", intro + doc + "\n\nPregunta: entre los sondeos del sector Norte con profundidad mayor de 80 m, ¿cuál tiene el RQD más alto? (si hay empate, el más profundo). Termina con una línea `RESPUESTA: <código>`.",
         lambda t: 1.0 if re.search(r"RESPUESTA\s*:\s*\**\s*" + re.escape(norte80["codigo"]), t) else 0.0, norte80["codigo"]),
        ("l2_contar", intro + doc + "\n\nPregunta: ¿cuántos sondeos del sector Sur tienen yeso como litología dominante?" + SUF,
         lambda t: float(last_number(t) == n_yeso_sur), n_yeso_sur),
        ("l3_sumar", intro + doc + "\n\nPregunta: ¿cuál es la suma de las profundidades de todos los sondeos del sector Este cuya litología dominante es caliza? Da un decimal." + SUF,
         lambda t: float(last_number(t) is not None and abs(last_number(t) - suma_este_caliza) <= 0.15), suma_este_caliza),
    ]

# --------------------------------------------------------------------------- agente con varias herramientas
DATOS_TIEMPO = {"cartagena": {"temperatura": 18.4, "estado": "nublado"}, "murcia": {"temperatura": 21.7, "estado": "soleado"},
                "lorca": {"temperatura": 19.9, "estado": "despejado"}}
SONDEOS = {"mina sur": [{"codigo": "MS-01", "profundidad": 42}, {"codigo": "MS-07", "profundidad": 88}, {"codigo": "MS-12", "profundidad": 65}]}

def _tool_result(name, args):
    if name == "obtener_tiempo":
        return DATOS_TIEMPO.get(str(args.get("ciudad", "")).strip().lower(), {"error": "ciudad desconocida"})
    if name == "buscar_sondeos":
        lst = SONDEOS.get(str(args.get("proyecto", "")).strip().lower(), [])
        pm = _num(args.get("profundidad_min")) or 0
        return [s for s in lst if s["profundidad"] > pm]
    if name == "calcular_volumen":
        import math
        r, h = _num(args.get("radio_m")) or 0, _num(args.get("altura_m")) or 0
        return {"volumen_m3": round(math.pi * r * r * h / 3, 2)}
    return {"error": "herramienta desconocida"}

def agente(model_id, sampling, pregunta, max_turnos=6):
    msgs = [{"role": "user", "content": pregunta}]
    llamadas, t_total = [], 0.0
    for _ in range(max_turnos):
        j, w = chat_api(model_id, msgs, sampling)
        t_total += w
        m = j["choices"][0]["message"]
        calls = m.get("tool_calls") or []
        if not calls:
            return m.get("content") or "", llamadas, round(t_total, 2)
        msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": calls})
        for c in calls:
            try:
                args = json.loads(c["function"]["arguments"] or "{}")
            except Exception:
                args = {}
            llamadas.append((c["function"]["name"], args))
            msgs.append({"role": "tool", "tool_call_id": c.get("id", "0"), "content": json.dumps(_tool_result(c["function"]["name"], args), ensure_ascii=False)})
    return "", llamadas, round(t_total, 2)

def agent_tasks(model_id, sampling):
    out = []
    txt, ll, w = agente(model_id, sampling, "¿Qué tiempo hace ahora en Cartagena, en Murcia y en Lorca? Dime cuál de las tres está más caliente y con qué temperatura.")
    ciudades = {str(a.get("ciudad", "")).lower() for n, a in ll if n == "obtener_tiempo"}
    s = (len(ciudades & {"cartagena", "murcia", "lorca"}) / 3) * 0.5 + 0.5 * ("murcia" in txt.lower() and "21" in txt)
    out.append(("a1_tres_ciudades", s, w, f"{sorted(ciudades)} | {txt[:120]}"))
    txt, ll, w = agente(model_id, sampling, "En el proyecto Mina Sur, busca los sondeos de más de 50 m. Luego calcula el volumen de un acopio cónico cuyo radio en metros es la profundidad del sondeo más profundo dividida entre 4, y cuya altura es 6 m. Dame el volumen en m³.")
    nombres = [n for n, _ in ll]
    vol = [a for n, a in ll if n == "calcular_volumen"]
    ok_r = any(abs((_num(a.get("radio_m")) or 0) - 22) < 0.01 and abs((_num(a.get("altura_m")) or 0) - 6) < 0.01 for a in vol)
    s = 0.25 * ("buscar_sondeos" in nombres) + 0.25 * ok_r + 0.5 * bool(re.search(r"3\.?041[,.]?\d*|3041", txt.replace(" ", "")))
    out.append(("a2_cadena", s, w, f"{nombres} | {txt[:120]}"))
    return out

# --------------------------------------------------------------------------- instrucciones múltiples
INSTR = ("i1_restricciones", "Escribe un texto sobre el control del agua en una cantera que cumpla TODAS estas reglas: (1) exactamente 3 frases, cada una terminada en punto; "
         "(2) la segunda frase debe contener la palabra «piezómetro»; (3) ninguna frase puede contener comas; (4) entre 35 y 55 palabras en total; (5) no uses la palabra «agua». "
         "Escribe solo el texto.")

def score_instr(t):
    t = t.strip()
    frases = [f.strip() for f in re.split(r"(?<=\.)\s+", t) if f.strip()]
    pal = len(re.findall(r"\b\w+\b", t))
    checks = [len(frases) == 3 and all(f.endswith(".") for f in frases),
              len(frases) >= 2 and "piezómetro" in frases[1].lower(),
              "," not in t,
              35 <= pal <= 55,
              not re.search(r"\bagua\b", t.lower())]
    return sum(checks) / 5, f"{len(frases)} frases, {pal} palabras, {checks}"
