"""Herramientas propias del banco para la spec 012: cajón de arena, web en copia fija y normas.
Todas devuelven texto. Las rutas relativas son relativas a la carpeta de trabajo de la tarea."""
from __future__ import annotations
import json, os, pathlib, re, subprocess, sys, textwrap, unicodedata

from agente import Herramienta, RAIZ, ruta_permitida

PY = sys.executable
MAX_LEER = 30000


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _palabras(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", _norm(t)) if len(w) > 2]


# ----------------------------------------------------------------------------- cajón de arena
class Cajon:
    def __init__(self, carpeta: pathlib.Path):
        self.base = carpeta
        carpeta.mkdir(parents=True, exist_ok=True)

    def _ruta(self, ruta: str) -> pathlib.Path:
        p = pathlib.Path(ruta)
        p = p if p.is_absolute() else self.base / p
        p = p.resolve()
        if not ruta_permitida(str(p), self.base):
            raise PermissionError(f"ruta fuera de la carpeta de trabajo {self.base}")
        return p

    def leer_fichero(self, ruta: str, desde_linea: int = 1) -> str:
        p = self._ruta(ruta)
        lineas = p.read_text(encoding="utf-8", errors="replace").splitlines()
        t = "\n".join(f"{i}: {l}" for i, l in enumerate(lineas[desde_linea - 1:], start=desde_linea))
        return t[:MAX_LEER] + ("\n[... recortado; usa desde_linea para seguir]" if len(t) > MAX_LEER else "")

    def escribir_fichero(self, ruta: str, contenido: str) -> str:
        p = self._ruta(ruta)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(contenido, encoding="utf-8")
        return f"Escrito {p.relative_to(self.base)} ({len(contenido)} caracteres)."

    def borrar_fichero(self, ruta: str) -> str:
        p = self._ruta(ruta)
        p.unlink()
        return f"Borrado {p.relative_to(self.base)}."

    def listar_ficheros(self, ruta: str = ".") -> str:
        p = self._ruta(ruta)
        out = []
        for q in sorted(p.rglob("*")):
            if "__pycache__" in q.parts:
                continue
            out.append(f"{q.relative_to(p)}{'/' if q.is_dir() else f'  ({q.stat().st_size} bytes)'}")
        return "\n".join(out) or "(vacía)"

    def ejecutar_python(self, fichero: str, argumentos: str = "") -> str:
        p = self._ruta(fichero)
        try:
            r = subprocess.run([PY, "-I", str(p), *argumentos.split()], cwd=self.base, capture_output=True,
                               text=True, timeout=120, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return "ERROR: más de 120 s"
        return (f"código de salida {r.returncode}\n--- stdout ---\n{r.stdout[-6000:]}\n--- stderr ---\n{r.stderr[-6000:]}")

    def ejecutar_tests(self, fichero: str) -> str:
        """Ejecuta las funciones test_* de un fichero (estilo pytest) y da el resultado de cada una."""
        return correr_tests(self.base, self._ruta(fichero))

    def herramientas(self, *nombres: str) -> list[Herramienta]:
        cat = {
            "leer_fichero": Herramienta("leer_fichero", "Lee un fichero de texto de la carpeta de trabajo (con números de línea).",
                {"type": "object", "properties": {"ruta": {"type": "string"}, "desde_linea": {"type": "integer"}}, "required": ["ruta"]},
                self.leer_fichero),
            "escribir_fichero": Herramienta("escribir_fichero", "Crea o sobrescribe un fichero de texto en la carpeta de trabajo.",
                {"type": "object", "properties": {"ruta": {"type": "string"}, "contenido": {"type": "string"}}, "required": ["ruta", "contenido"]},
                self.escribir_fichero),
            "borrar_fichero": Herramienta("borrar_fichero", "Borra un fichero de la carpeta de trabajo.",
                {"type": "object", "properties": {"ruta": {"type": "string"}}, "required": ["ruta"]}, self.borrar_fichero),
            "listar_ficheros": Herramienta("listar_ficheros", "Lista los ficheros de la carpeta de trabajo (o de una subcarpeta).",
                {"type": "object", "properties": {"ruta": {"type": "string"}}}, self.listar_ficheros),
            "ejecutar_python": Herramienta("ejecutar_python", "Ejecuta un script Python de la carpeta de trabajo (máx. 120 s) y devuelve la salida.",
                {"type": "object", "properties": {"fichero": {"type": "string"}, "argumentos": {"type": "string", "description": "argumentos separados por espacios"}},
                 "required": ["fichero"]}, self.ejecutar_python),
            "ejecutar_tests": Herramienta("ejecutar_tests", "Ejecuta las funciones test_* de un fichero de tests y dice cuáles pasan y cuáles fallan.",
                {"type": "object", "properties": {"fichero": {"type": "string"}}, "required": ["fichero"]}, self.ejecutar_tests),
        }
        return [cat[n] for n in nombres]


_RUNNER = textwrap.dedent("""\
    import importlib.util, sys, traceback, os
    sys.path.insert(0, os.getcwd())
    spec = importlib.util.spec_from_file_location("_t", sys.argv[1]); m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    except Exception:
        print("ERROR al importar los tests:"); traceback.print_exc(limit=3); print("OK 0/1"); sys.exit()
    ts = [n for n in dir(m) if n.startswith("test_") and callable(getattr(m, n))]
    ok = 0
    for n in ts:
        try:
            getattr(m, n)(); ok += 1; print("PASA", n)
        except Exception as e:
            print("FALLA", n, "->", type(e).__name__, str(e)[:300])
    print(f"OK {ok}/{len(ts)}")
    """)


def correr_tests(carpeta: pathlib.Path, fichero: pathlib.Path, timeout=180) -> str:
    runner = carpeta / "_runner_tests.py"
    runner.write_text(_RUNNER, encoding="utf-8")
    try:
        r = subprocess.run([PY, "-I", str(runner), str(fichero)], cwd=carpeta, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        out = (r.stdout + ("\n" + r.stderr if r.stderr.strip() else ""))[-8000:]
    except subprocess.TimeoutExpired:
        out = "ERROR: los tests tardan más de 180 s\nOK 0/1"
    finally:
        runner.unlink(missing_ok=True)
    return out


def nota_tests(salida: str) -> float:
    m = re.findall(r"OK (\d+)/(\d+)", salida)
    if not m:
        return 0.0
    a, b = map(int, m[-1])
    return a / b if b else 0.0


# ----------------------------------------------------------------------------- web en copia fija
class Web:
    def __init__(self):
        d = RAIZ / "web"
        self.paginas = []
        for f in ("indice_real.json", "indice_sintetico.json"):
            if (d / f).exists():
                for p in json.loads((d / f).read_text(encoding="utf-8")):
                    p["texto"] = (d / p["fichero"]).read_text(encoding="utf-8")
                    self.paginas.append(p)

    def buscar_web(self, consulta: str) -> str:
        q = set(_palabras(consulta))
        puntos = []
        for p in self.paginas:
            ws = _palabras(p["titulo"] + " " + p["texto"])
            tit = set(_palabras(p["titulo"]))
            s = sum(min(ws.count(w), 20) for w in q) + 15 * len(q & tit)
            if s:
                puntos.append((s, p))
        puntos.sort(key=lambda x: -x[0])
        if not puntos:
            return "Sin resultados."
        out = []
        for _, p in puntos[:6]:
            frag = re.sub(r"\s+", " ", p["texto"][:300])
            out.append(f"- {p['titulo']}\n  {p['url']}\n  {frag}...")
        return "Resultados:\n" + "\n".join(out)

    def leer_url(self, url: str, parte: int = 1) -> str:
        u = url.strip().rstrip("/")
        for p in self.paginas:
            if p["url"].rstrip("/").lower() == u.lower() or requests_unquote(p["url"]).rstrip("/").lower() == requests_unquote(u).lower():
                t = p["texto"]
                trozos = [t[i:i + MAX_LEER] for i in range(0, len(t), MAX_LEER)] or [""]
                parte = max(1, min(parte, len(trozos)))
                cab = f"URL: {p['url']}\nTítulo: {p['titulo']}\n(parte {parte} de {len(trozos)})\n\n"
                return cab + trozos[parte - 1]
        return "ERROR: página no disponible. En esta prueba solo se pueden leer las páginas que devuelve buscar_web."

    def herramientas(self) -> list[Herramienta]:
        return [
            Herramienta("buscar_web", "Busca páginas web y devuelve título, URL y un fragmento de cada resultado.",
                        {"type": "object", "properties": {"consulta": {"type": "string"}}, "required": ["consulta"]}, self.buscar_web),
            Herramienta("leer_url", "Lee el texto de una página web (en partes de 30 000 caracteres).",
                        {"type": "object", "properties": {"url": {"type": "string"}, "parte": {"type": "integer"}}, "required": ["url"]}, self.leer_url),
        ]


def requests_unquote(u: str) -> str:
    from urllib.parse import unquote
    return unquote(u)


# ----------------------------------------------------------------------------- normas
class Normas:
    def __init__(self, claves: list[str]):
        d = RAIZ / "normas"
        self.normas = {}
        for k in claves:
            if k == "cte_se_c":
                txt = (d / "cte_se_c.txt").read_text(encoding="utf-8")
                bloques = [{"titulo": f"Página {i}", "texto": t} for i, t in enumerate(txt.split("[página ")[1:], start=1)]
                self.normas[k] = {"titulo": "CTE DB SE-C Seguridad estructural: Cimientos", "bloques": bloques}
            else:
                self.normas[k] = json.loads((d / f"{k}.json").read_text(encoding="utf-8"))

    def listar_normas(self) -> str:
        return "\n".join(f"- {k}: {v['titulo']} ({len(v['bloques'])} bloques)" for k, v in self.normas.items())

    def buscar_en_norma(self, norma: str, consulta: str, max_resultados: int = 6) -> str:
        if norma not in self.normas:
            return f"ERROR: norma desconocida. Disponibles:\n{self.listar_normas()}"
        q = _palabras(consulta)
        res = []
        for b in self.normas[norma]["bloques"]:
            ws = _palabras(b["titulo"] + " " + b["texto"])
            s = sum(min(ws.count(w), 10) for w in set(q))
            if s:
                res.append((s, b))
        res.sort(key=lambda x: -x[0])
        if not res:
            return "Sin resultados."
        return "\n\n".join(f"### {b['titulo']}\n{b['texto'][:700]}{'...' if len(b['texto']) > 700 else ''}"
                           for _, b in res[:max(1, min(max_resultados, 10))])

    def leer_articulo(self, norma: str, articulo: str) -> str:
        if norma not in self.normas:
            return f"ERROR: norma desconocida. Disponibles:\n{self.listar_normas()}"
        a = _norm(articulo).replace("articulo", "").replace("art.", "").strip()
        cands = []
        for b in self.normas[norma]["bloques"]:
            t = _norm(b["titulo"]).replace("articulo", "").strip(" .")
            if t == a or t == f"pagina {a}" or t.split(".")[0].strip() == a:
                cands.append(b)
        if not cands:
            return f"No encontrado «{articulo}». Usa buscar_en_norma para localizarlo."
        return "\n\n".join(f"### {b['titulo']}\n{b['texto'][:MAX_LEER]}" for b in cands[:2])

    def herramientas(self) -> list[Herramienta]:
        return [
            Herramienta("listar_normas", "Lista las normas disponibles (clave y título).", {"type": "object", "properties": {}}, self.listar_normas),
            Herramienta("buscar_en_norma", "Busca en una norma y devuelve los artículos más relacionados (resumidos).",
                        {"type": "object", "properties": {"norma": {"type": "string"}, "consulta": {"type": "string"},
                                                          "max_resultados": {"type": "integer"}}, "required": ["norma", "consulta"]},
                        self.buscar_en_norma),
            Herramienta("leer_articulo", "Devuelve el texto completo de un artículo, anexo o página de una norma (p. ej. «Artículo 9», «diecisiete», «ANEXO I», «17» para la página 17 del CTE).",
                        {"type": "object", "properties": {"norma": {"type": "string"}, "articulo": {"type": "string"}}, "required": ["norma", "articulo"]},
                        self.leer_articulo),
        ]
