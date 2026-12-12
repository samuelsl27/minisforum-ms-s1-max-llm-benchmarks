"""Arnés de agente con MCP reales (spec 012).

El mismo arnés para cualquier servidor compatible con OpenAI (gufo, LM Studio...): solo cambia la URL.
- Conecta los MCP del equipo por stdio con sus lanzadores (los mismos que usan las apps).
- Da al modelo las herramientas MCP permitidas en cada tarea, más herramientas propias del banco.
- Guardián: bloquea herramientas que ejecutan código o actúan sobre documentos abiertos del usuario,
  y cualquier ruta fuera de C:\\IA_Pruebas\\spec012. Lo bloqueado se registra y cuenta en contra.
- Registra la conversación completa: mensajes, llamadas, resultados, tokens y tiempos.
"""
from __future__ import annotations

import asyncio, base64, json, os, pathlib, re, time
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

RAIZ = pathlib.Path(r"C:\IA_Pruebas\spec012")
CMD = r"C:\Windows\System32\cmd.exe"
LANZADORES = {
    "qgis": [r"C:\QGIS_MCP\qgis-mcp-launch.bat", "compound"],
    "bricscad": [r"C:\BricsCAD_MCP\bricscad-mcp-launch.bat"],
    "vectorcraft": [r"C:\ArtCraft_MCP\vectorcraft-mcp-launch.bat", "sinventana"],
    "word": [r"C:\Word_MCP\word-mcp-launch.bat", "local"],
}
# Herramientas que el modelo no puede usar (el arnés sí, con privilegiado=True).
BLOQUEADAS = {
    "qgis": {"code", "batch", "settings", "plugins", "connection"},
    "bricscad": {"execute_lisp"},
    "vectorcraft": set(),
    "word": {"word_mcp_estado"},
}
BLOQUEADAS_PREFIJO = {"word": ("word_live_",)}  # actuarían sobre los Word abiertos del usuario

MUESTREO = {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "repeat_penalty": 1.0,
            "reasoning_effort": "low"}
MAX_RESULTADO = 30000  # caracteres de cada resultado de herramienta que ve el modelo
_RUTA = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\|~[\\/])")


def ruta_permitida(texto: str, raiz: pathlib.Path = RAIZ) -> bool:
    try:
        p = pathlib.Path(os.path.expanduser(texto)).resolve()
        return p == raiz.resolve() or raiz.resolve() in p.parents
    except Exception:
        return False


def rutas_prohibidas(obj: Any) -> list[str]:
    """Rutas absolutas fuera de RAIZ en cualquier cadena de los argumentos (recursivo)."""
    malas: list[str] = []
    if isinstance(obj, str):
        for trozo in re.split(r"[\s\"'|,;]+", obj):
            if _RUTA.match(trozo) and not ruta_permitida(trozo):
                malas.append(trozo)
    elif isinstance(obj, dict):
        for v in obj.values():
            malas += rutas_prohibidas(v)
    elif isinstance(obj, list):
        for v in obj:
            malas += rutas_prohibidas(v)
    return malas


@dataclass
class Herramienta:
    """Herramienta propia del banco (no MCP)."""
    nombre: str
    descripcion: str
    parametros: dict
    fn: Callable[..., Any]  # puede ser síncrona o asíncrona; devuelve str o dict

    def openai(self) -> dict:
        return {"type": "function", "function": {"name": self.nombre, "description": self.descripcion,
                                                 "parameters": self.parametros}}


class PoolMCP:
    """Sesiones MCP abiertas durante una pasada. Se reconectan si caen."""

    def __init__(self):
        self.pila = AsyncExitStack()
        self.ses: dict[str, ClientSession] = {}
        self.herr: dict[str, list] = {}

    async def abrir(self, nombre: str):
        if nombre in self.ses:
            return
        env = dict(os.environ)
        if nombre == "vectorcraft":
            env["VECTORCRAFT_MCP_ROOT"] = str(RAIZ)  # confina lecturas y escrituras
        p = StdioServerParameters(command=CMD, args=["/d", "/c", *LANZADORES[nombre]], env=env, cwd=str(RAIZ))
        errlog = open(RAIZ / f"mcp_{nombre}.stderr.log", "a", encoding="utf-8")
        r, w = await self.pila.enter_async_context(stdio_client(p, errlog=errlog))
        s = await self.pila.enter_async_context(ClientSession(r, w))
        await asyncio.wait_for(s.initialize(), 180)
        self.ses[nombre] = s
        self.herr[nombre] = (await s.list_tools()).tools

    async def cerrar(self):
        await self.pila.aclose()
        self.ses.clear()

    def permitida(self, servidor: str, herramienta: str) -> bool:
        if herramienta in BLOQUEADAS.get(servidor, set()):
            return False
        return not any(herramienta.startswith(p) for p in BLOQUEADAS_PREFIJO.get(servidor, ()))

    def openai(self, servidor: str, excluir: set[str] = frozenset()) -> list[dict]:
        out = []
        for t in self.herr[servidor]:
            if self.permitida(servidor, t.name) and t.name not in excluir:
                out.append({"type": "function", "function": {
                    "name": f"{servidor}__{t.name}", "description": (t.description or "")[:4000],
                    "parameters": t.input_schema or {"type": "object", "properties": {}}}})
        return out

    async def llamar(self, servidor: str, herramienta: str, args: dict, privilegiado=False,
                     carpeta_imagenes: pathlib.Path | None = None, timeout=600) -> dict:
        """Devuelve {'ok', 'texto', 'imagenes', 'bloqueada'}."""
        if not privilegiado:
            if not self.permitida(servidor, herramienta):
                return {"ok": False, "bloqueada": "herramienta no permitida en esta prueba",
                        "texto": f"ERROR: la herramienta {servidor}__{herramienta} no está permitida.", "imagenes": []}
            malas = rutas_prohibidas(args)
            if malas:
                return {"ok": False, "bloqueada": f"ruta fuera de {RAIZ}: {malas[:3]}",
                        "texto": f"ERROR: solo se puede trabajar dentro de {RAIZ}. Rutas rechazadas: {malas[:3]}",
                        "imagenes": []}
        await self.abrir(servidor)
        try:
            res = await asyncio.wait_for(self.ses[servidor].call_tool(herramienta, args), timeout)
        except Exception as e:
            return {"ok": False, "texto": f"ERROR al llamar a la herramienta: {e!r}"[:2000], "imagenes": [], "bloqueada": None}
        textos, imgs = [], []
        for c in res.content:
            tipo = getattr(c, "type", "")
            if tipo == "text":
                textos.append(c.text)
            elif tipo == "image":
                ruta = None
                if carpeta_imagenes:
                    carpeta_imagenes.mkdir(parents=True, exist_ok=True)
                    ruta = carpeta_imagenes / f"img_{int(time.time()*1000)}.png"
                    ruta.write_bytes(base64.b64decode(c.data))
                imgs.append(str(ruta) if ruta else "(no guardada)")
                textos.append(f"[imagen {c.mime_type} omitida: el modelo no ve imágenes en esta prueba]")
            else:
                textos.append(f"[{tipo}]")
        sc = getattr(res, "structured_content", None)
        if sc and not textos:
            textos.append(json.dumps(sc, ensure_ascii=False))
        return {"ok": not getattr(res, "is_error", False), "texto": "\n".join(textos), "imagenes": imgs, "bloqueada": None}


def _post(url: str, body: dict, timeout=3600) -> dict:
    r = requests.post(url.rstrip("/") + "/chat/completions", json=body, timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:500]}")
    return r.json()


def modelo_por_defecto(url: str) -> str:
    r = requests.get(url.rstrip("/") + "/models", timeout=30)
    r.raise_for_status()
    return r.json()["data"][0]["id"]


async def agente(url: str, modelo: str, sistema: str, usuario: str, pool: PoolMCP,
                 servidores: list[str], locales: list[Herramienta], *, excluir: set[str] = frozenset(),
                 max_turnos=25, max_tokens_total=32768, max_tokens_llamada=16384,
                 carpeta: pathlib.Path | None = None) -> dict:
    """Bucle de agente. Devuelve la conversación y sus métricas."""
    herramientas: list[dict] = []
    for s in servidores:
        await pool.abrir(s)
        herramientas += pool.openai(s, excluir)
    herramientas += [h.openai() for h in locales]
    por_nombre = {h.nombre: h for h in locales}
    msgs = [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]
    llamadas, turnos = [], []
    tok_in = tok_out = 0
    t0 = time.time()
    fin, final = "max_turnos", ""
    for turno in range(1, max_turnos + 1):
        restante = max_tokens_total - tok_out
        if restante <= 256:
            fin = "presupuesto_tokens"
            break
        body = {"model": modelo, "messages": msgs, "tools": herramientas, "max_tokens": min(max_tokens_llamada, restante),
                **MUESTREO}
        ti = time.time()
        try:
            j = await asyncio.to_thread(_post, url, body)
        except Exception as e:
            fin = f"error_llm: {e!r}"[:500]
            break
        u = j.get("usage") or {}
        tok_in += u.get("prompt_tokens") or 0
        tok_out += u.get("completion_tokens") or 0
        ch = j["choices"][0]
        m = ch["message"]
        contenido = m.get("content") or ""
        razon = m.get("reasoning_content") or m.get("reasoning") or ""
        calls = m.get("tool_calls") or []
        turnos.append({"turno": turno, "s": round(time.time() - ti, 2), "prompt_tokens": u.get("prompt_tokens"),
                       "completion_tokens": u.get("completion_tokens"), "finish": ch.get("finish_reason"),
                       "razonamiento_chars": len(razon), "n_llamadas": len(calls)})
        msgs.append({"role": "assistant", "content": contenido, **({"tool_calls": calls} if calls else {})})
        if not calls:
            final = contenido
            fin = "respuesta" if ch.get("finish_reason") != "length" else "cortada_por_longitud"
            break
        for c in calls:
            nombre = c["function"]["name"]
            tc = time.time()
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
                if not isinstance(args, dict):
                    raise ValueError("los argumentos no son un objeto JSON")
            except Exception as e:
                res = {"ok": False, "texto": f"ERROR: argumentos JSON no válidos: {e}", "imagenes": [], "bloqueada": None}
                args = c["function"].get("arguments")
            else:
                if nombre in por_nombre:
                    h = por_nombre[nombre]
                    malas = rutas_prohibidas(args)
                    if malas:
                        res = {"ok": False, "bloqueada": f"ruta fuera de {RAIZ}: {malas[:3]}",
                               "texto": f"ERROR: solo se puede trabajar dentro de {RAIZ}.", "imagenes": []}
                    else:
                        try:
                            v = h.fn(**args)
                            if asyncio.iscoroutine(v):
                                v = await v
                            res = {"ok": True, "texto": v if isinstance(v, str) else json.dumps(v, ensure_ascii=False),
                                   "imagenes": [], "bloqueada": None}
                        except Exception as e:
                            res = {"ok": False, "texto": f"ERROR: {e!r}"[:2000], "imagenes": [], "bloqueada": None}
                elif "__" in nombre and nombre.split("__", 1)[0] in servidores:
                    srv, herr = nombre.split("__", 1)
                    res = await pool.llamar(srv, herr, args, carpeta_imagenes=carpeta)
                else:
                    res = {"ok": False, "texto": f"ERROR: no existe la herramienta {nombre}.", "imagenes": [], "bloqueada": None}
            texto = res["texto"] or ""
            if len(texto) > MAX_RESULTADO:
                texto = texto[:MAX_RESULTADO] + f"\n[... recortado: {len(res['texto'])} caracteres en total]"
            llamadas.append({"turno": turno, "nombre": nombre, "args": args, "ok": res["ok"],
                             "bloqueada": res.get("bloqueada"), "s": round(time.time() - tc, 2),
                             "resultado": texto[:4000], "imagenes": res.get("imagenes", [])})
            msgs.append({"role": "tool", "tool_call_id": c.get("id") or nombre, "content": texto})
    return {"fin": fin, "respuesta": final, "turnos": turnos, "llamadas": llamadas, "mensajes": msgs,
            "tokens_entrada": tok_in, "tokens_salida": tok_out, "segundos": round(time.time() - t0, 1),
            "n_herramientas": len(herramientas), "bloqueos": sum(1 for x in llamadas if x["bloqueada"])}
