"""Agentes, mensajes y equipos: la pieza común de todos los capítulos.

Un agente es un modelo con unas instrucciones, unas herramientas y su propia
conversación. Aquí cada agente trabaja como un generador de Python: cuando necesita
que el modelo responda, se para con «yield» y entrega su conversación; el
planificador (ejecutar) junta las conversaciones que esperan, las genera en un solo
lote y le devuelve a cada agente su respuesta. Así, un agente que delega en otro
solo tiene que esperarlo con «yield from», y muchos agentes trabajan a la vez sin
hilos ni procesos.
"""
import inspect
import json
import re
from dataclasses import dataclass, field

LIMITE_ENTRADA = 12_000   # tokens de una conversación: más no cabe en la T4
MAX_TOKENS = 600          # tokens nuevos por respuesta


@dataclass
class Peticion:
    """Lo que un agente entrega al planificador cuando necesita al modelo."""
    agente: str
    mensajes: list
    esquemas: list = field(default_factory=list)


@dataclass
class Respuesta:
    """Lo que el planificador le devuelve: el texto y lo que ha costado."""
    texto: str
    tokens_entrada: int
    tokens_salida: int
    cortada: bool = False   # la conversación ya no cabía y no se generó nada


def herramienta(descripcion, **parametros):
    """Decora una función para usarla como herramienta. Cada parámetro se describe
    con una frase; todos son de texto salvo que se diga «(número)»."""
    def decorar(funcion):
        propiedades = {nombre: {"type": "number" if "(número)" in texto else "string",
                                "description": texto.replace("(número)", "").strip()}
                       for nombre, texto in parametros.items()}
        funcion.esquema = {"type": "function", "function": {
            "name": funcion.__name__, "description": descripcion,
            "parameters": {"type": "object", "properties": propiedades,
                           "required": list(parametros)}}}
        return funcion
    return decorar


def leer_llamadas(texto):
    """Las llamadas {name, arguments} que el modelo escribe entre <tool_call> y
    </tool_call>. Una llamada que no se entiende queda con name None."""
    llamadas = []
    for bloque in re.findall(r"<tool_call>(.*?)(?:</tool_call>|$)", texto, re.S):
        try:
            datos = json.loads(bloque.strip(), strict=False)
        except ValueError:
            datos = None
        if isinstance(datos, dict) and "name" in datos:
            argumentos = datos.get("arguments", {})
            llamadas.append({"name": datos["name"],
                             "arguments": argumentos if isinstance(argumentos, dict)
                             else {}})
        else:
            llamadas.append({"name": None, "arguments": {}})
    return llamadas


class Agente:
    """Un agente: nombre, instrucciones y herramientas. Las herramientas pueden ser
    funciones normales o generadores que esperan a otros agentes. «revisar», si se
    da, mira cada respuesta final antes de aceptarla: devuelve None para aceptarla
    o un aviso, que se le da al agente para que siga trabajando. «memoria», si se
    da, es el máximo de caracteres de su conversación (ver recortar)."""

    def __init__(self, nombre, instrucciones, herramientas=(), max_pasos=10,
                 revisar=None, memoria=None):
        self.nombre = nombre
        self.revisar = revisar
        self.instrucciones = instrucciones
        self.herramientas = {h.__name__: h for h in herramientas}
        self.esquemas = [h.esquema for h in herramientas]
        self.max_pasos, self.memoria = max_pasos, memoria

    def trabajar(self, encargo, traza):
        """El bucle del agente. Anota en la traza cada respuesta y cada herramienta,
        y devuelve su respuesta final (o "" si se queda sin pasos o sin sitio)."""
        mensajes = [{"role": "system", "content": self.instrucciones},
                    {"role": "user", "content": encargo}]
        traza.append({"agente": self.nombre, "tipo": "encargo", "texto": encargo})
        for _ in range(self.max_pasos):
            if self.memoria:
                recortar(mensajes, self.memoria)
            respuesta = yield Peticion(self.nombre, mensajes, self.esquemas)
            traza.append({"agente": self.nombre, "tipo": "respuesta",
                          "texto": respuesta.texto, "cortada": respuesta.cortada,
                          "tokens_entrada": respuesta.tokens_entrada,
                          "tokens_salida": respuesta.tokens_salida})
            if respuesta.cortada:
                return ""
            llamadas = leer_llamadas(respuesta.texto)
            if not llamadas:
                aviso = self.revisar(respuesta.texto, traza) if self.revisar else None
                if aviso is None:
                    return respuesta.texto
                mensajes += [{"role": "assistant", "content": respuesta.texto},
                             {"role": "user", "content": aviso}]
                traza.append({"agente": self.nombre, "tipo": "aviso", "texto": aviso})
                continue
            mensajes.append({"role": "assistant",
                             "content": respuesta.texto.split("<tool_call>")[0].strip(),
                             "tool_calls": [{"type": "function", "function": l}
                                            for l in llamadas if l["name"]]})
            for llamada in llamadas:
                resultado = yield from self.usar(llamada)
                traza.append({"agente": self.nombre, "tipo": "herramienta",
                              "nombre": llamada["name"],
                              "argumentos": llamada["arguments"],
                              "resultado": resultado})
                mensajes.append({"role": "tool", "name": llamada["name"] or "?",
                                 "content": json.dumps(resultado, ensure_ascii=False)})
        return ""

    def usar(self, llamada):
        """Ejecuta una herramienta. Si es un generador (otro agente trabajando), se
        espera a que termine con yield from."""
        funcion = self.herramientas.get(llamada["name"])
        if funcion is None:
            return {"error": f"No existe la herramienta {llamada['name']}."}
        try:
            if inspect.isgeneratorfunction(funcion):
                return (yield from funcion(**llamada["arguments"]))
            return funcion(**llamada["arguments"])
        except TypeError as error:
            return {"error": f"Argumentos no válidos: {error}"}


def en_paralelo(trabajos):
    """Espera a varios trabajos (generadores) a la vez y devuelve sus resultados en
    orden. Cada vez que se para, entrega al planificador las peticiones de todos."""
    resultados = [None] * len(trabajos)
    pendientes = {}
    for i, trabajo in enumerate(trabajos):
        _avanzar(i, trabajo, None, pendientes, resultados)
    while pendientes:
        orden = list(pendientes)
        respuestas = yield [pendientes[i][1] for i in orden]
        for i, respuesta in zip(orden, respuestas):
            trabajo = pendientes.pop(i)[0]
            _avanzar(i, trabajo, respuesta, pendientes, resultados)
    return resultados


def _avanzar(i, trabajo, respuesta, pendientes, resultados):
    """Lleva un trabajo hasta su siguiente petición, o guarda su resultado."""
    try:
        peticion = trabajo.send(respuesta)
    except StopIteration as fin:
        resultados[i] = fin.value
    else:
        pendientes[i] = (trabajo, peticion)


def ejecutar(modelo, trabajos, max_tokens=MAX_TOKENS, temperatura=0.0, semilla=None):
    """El planificador. Lleva varios trabajos a la vez hasta el final: en cada
    vuelta junta todas las peticiones pendientes (de cualquier agente) y las genera
    en lotes. Devuelve el resultado de cada trabajo, en orden."""
    return _hasta_el_final(en_paralelo(trabajos), modelo, max_tokens, temperatura,
                           semilla)


def _hasta_el_final(trabajo, modelo, max_tokens, temperatura, semilla):
    try:
        peticiones = trabajo.send(None)
        while True:
            peticiones = trabajo.send(_responder(modelo, peticiones, max_tokens,
                                                 temperatura, semilla))
    except StopIteration as fin:
        return fin.value


def _responder(modelo, peticiones, max_tokens, temperatura, semilla):
    """Una respuesta para cada petición. Una petición puede ser una lista de
    peticiones (un agente que espera a varios a la vez): se responde con una lista."""
    planas = []
    def aplanar(p):
        if isinstance(p, list):
            for q in p:
                aplanar(q)
        else:
            planas.append(p)
    aplanar(peticiones)
    textos = [modelo.plantilla(p.mensajes, p.esquemas) for p in planas]
    largos = [modelo.contar(t) for t in textos]
    caben = [i for i, n in enumerate(largos) if n <= LIMITE_ENTRADA]
    generadas = {i: Respuesta(*r) for i, r in zip(
        caben, modelo.generar([textos[i] for i in caben], max_tokens, temperatura,
                              semilla))}
    respuestas = iter([generadas[i] if i in generadas
                       else Respuesta("", largos[i], 0, cortada=True)
                       for i in range(len(planas))])
    def rehacer(p):
        return [rehacer(q) for q in p] if isinstance(p, list) else next(respuestas)
    return rehacer(peticiones)


def gasto(traza, agente=None):
    """Llamadas al modelo y tokens anotados en una traza (de un agente o de todos)."""
    filas = [t for t in traza if t["tipo"] == "respuesta"
             and (agente is None or t["agente"] == agente)]
    return {"llamadas": len(filas),
            "tokens_entrada": sum(t["tokens_entrada"] for t in filas),
            "tokens_salida": sum(t["tokens_salida"] for t in filas)}


def mostrar(traza, ancho=300):
    """Imprime una traza de forma legible: quién recibe qué encargo, qué responde
    y qué herramientas usa."""
    for t in traza:
        quien = f"[{t['agente']}]"
        if t["tipo"] == "encargo":
            print(f"{quien} ENCARGO: {t['texto'][:ancho]}")
        elif t["tipo"] == "respuesta":
            print(f"{quien} {t['texto'][:ancho]}")
        elif t["tipo"] == "aviso":
            print(f"{quien} AVISO: {t['texto'][:ancho]}")
        else:
            argumentos = json.dumps(t["argumentos"], ensure_ascii=False)[:ancho // 2]
            resultado = json.dumps(t["resultado"], ensure_ascii=False)[:ancho // 2]
            print(f"{quien}   -> {t['nombre']}({argumentos}) = {resultado}")


def recortar(mensajes, max_caracteres, intactos=2):
    """Si la conversación pasa de max_caracteres, cambia los resultados de
    herramientas más antiguos por un aviso corto, salvo los «intactos» últimos. Así
    un agente con muchos pasos no se queda sin sitio: lo que leyó hace tiempo se
    puede volver a pedir."""
    antiguos = [m for m in mensajes if m["role"] == "tool"
                and not m["content"].startswith('{"aviso": "Resultado antiguo')]
    antiguos = antiguos[:-intactos] if intactos else antiguos
    while sum(len(m["content"]) for m in mensajes) > max_caracteres and antiguos:
        mensaje = antiguos.pop(0)
        mensaje["content"] = json.dumps(
            {"aviso": "Resultado antiguo recortado; vuelve a pedirlo si lo necesitas.",
             "inicio": mensaje["content"][:150]}, ensure_ascii=False)
