"""Capítulo 11: fallos y evaluación de la coordinación. Primero, sin modelo, se
diseccionan las trazas guardadas del equipo del capítulo 1: qué fallos son de
coordinación y cuáles de un agente, y qué ve de ellos un comprobador hecho con
reglas. Después, con el modelo, el comprobador revisa en vivo la respuesta de la
recepción antes de aceptarla."""
import collections
import functools
import importlib
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path.cwd()                           # donde están datos/ y comun_libro/
REPOSITORIO = ("https://github.com/HernanDiaz/multi-agent-systems/"
               "archive/refs/heads/main.zip")
equipo = tienda = None                      # los módulos comunes, tras preparar()
TEMPERATURA = 0.7
DEPARTAMENTOS = ["ventas", "atencion", "taller", "alquiler", "empresas"]


def preparar():
    """Los datos de la tienda y los módulos comunes del libro. Si no están (en
    Colab), se descargan del repositorio del libro."""
    global equipo, tienda
    if not (RAIZ / "comun_libro" / "equipo.py").exists():
        with urllib.request.urlopen(REPOSITORIO) as respuesta:
            archivo = zipfile.ZipFile(io.BytesIO(respuesta.read()))
        for nombre in archivo.namelist():
            relativa = nombre.split("/", 1)[1]
            if relativa.startswith(("datos/", "comun_libro/")) and not nombre.endswith("/"):
                destino = RAIZ / relativa
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(archivo.read(nombre))
    sys.path.insert(0, str(RAIZ / "comun_libro"))
    equipo = importlib.import_module("equipo")
    tienda = importlib.import_module("tienda")


def trazas_guardadas(nombre):
    return json.loads((RAIZ / "datos" / "trazas" / nombre).read_text(encoding="utf-8"))


# --- El comprobador --------------------------------------------------------------------

RECEPCION = "recepcion"
# Un especialista que dice que no puede contestar porque le falta algo.
BLOQUEO = re.compile(
    r"no (puedo|es posible|se puede) (calcular|determinar|confirmar|saber|responder)|"
    r"no (tengo|dispongo de) (información|datos|acceso)|falta (el|la|un|una) dato|"
    r"necesito (que me|saber|conocer)|"
    r"(podrías|puedes|podría) (indicar|proporcionar|confirmar|decirme)", re.IGNORECASE)
# Palabras del mensaje que apuntan a cada departamento, sacadas de lo que atiende
# cada uno.
PISTAS = {"ventas": r"precio|cuest|env[ií]o|plazos|existencias|unidades|reposici|compr",
          "atencion": r"CN-\d|devol|garant[ií]a|pagu[eé]|cambiar|estado",
          "taller": r"revisi[oó]n|repar|taller|pinch|c[aá]mara|cubierta|freno|"
                    r"bater[ií]a|diagn[oó]stico|mano de obra",
          "alquiler": r"alquil|fianza|ruta guiada|seguro",
          "empresas": r"empresa|flota|renting|bono|cuota"}
NUMERO = re.compile(r"\d+(?:[.,]\d+)?")
FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


def numeros(texto):
    """Los números de un texto, como floats (19,5 y 19.5 cuentan igual)."""
    return {float(n.replace(",", ".")) for n in NUMERO.findall(texto)}


def final_de(texto):
    """Lo que hay detrás de «RESPUESTA:» en la última línea que lo lleva, o None."""
    lineas = [l for l in texto.splitlines() if "RESPUESTA:" in l.upper()]
    return lineas[-1].split(":", 1)[1].strip(" *") if lineas else None


def consultas(traza):
    """Las preguntas de la recepción: (departamento, pregunta, respuesta)."""
    return [(p["argumentos"].get("departamento", "").strip().lower(),
             p["argumentos"].get("pregunta", ""),
             p["resultado"].get("respuesta", "") if isinstance(p["resultado"], dict) else "")
            for p in traza if p["agente"] == RECEPCION and p["tipo"] == "herramienta"
            and p["nombre"] == "consultar"]


def mensaje_de(traza):
    """El mensaje del cliente: el primer encargo de la recepción."""
    return next(p["texto"] for p in traza
                if p["agente"] == RECEPCION and p["tipo"] == "encargo")


def sin_preguntar(traza, departamentos):
    """Los departamentos a los que apunta el mensaje y a los que nadie ha preguntado."""
    preguntados = {d for d, _, _ in consultas(traza)}
    return [d for d in departamentos
            if re.search(PISTAS[d], mensaje_de(traza), re.IGNORECASE)
            and d not in preguntados]


def bloqueados(traza):
    """Los departamentos que contestaron que les faltaba un dato."""
    return [d for d, _, r in consultas(traza)
            if BLOQUEO.search(r) or r.strip() in ("", "(sin respuesta)")]


def sin_origen(traza, final, manuales):
    """La respuesta final si es una cifra o una fecha que no sale ni del mensaje,
    ni de los manuales, ni de ninguna herramienta (las respuestas de los
    especialistas no cuentan: son texto del modelo); si no, None."""
    respuesta = final_de(final or "")
    if not respuesta:
        return None
    textos = [manuales, mensaje_de(traza)] + [
        json.dumps(p["resultado"], ensure_ascii=False) for p in traza
        if p["tipo"] == "herramienta" and p["nombre"] != "consultar"]
    origen = "\n".join(textos)
    fecha = FECHA.search(respuesta)
    if fecha:
        return None if fecha.group() in origen else fecha.group()
    numero = numeros(respuesta)
    return respuesta if numero and not numero & numeros(origen) else None


def avisos(traza, final, departamentos, manuales):
    """Lo que el comprobador ve en una traza: parejas (tipo, detalle)."""
    hallados = [("departamento sin preguntar", d) for d in sin_preguntar(traza, departamentos)]
    hallados += [("especialista bloqueado", d) for d in bloqueados(traza)]
    cifra = sin_origen(traza, final, manuales)
    if cifra:
        hallados.append(("respuesta sin origen", cifra))
    return hallados


def revisor(departamentos, manuales, solo_bloqueos=False):
    """Una función revisar para la recepción (ver equipo.Agente): mira su respuesta
    final y, si encuentra algo, le devuelve un aviso para que siga trabajando. Avisa
    una sola vez por consulta, para que el coste no se dispare. Con solo_bloqueos,
    usa solo la regla de los especialistas bloqueados."""
    def revisar(texto, traza):
        if any(p["agente"] == RECEPCION and p["tipo"] == "aviso" for p in traza):
            return None
        partes = [f"El mensaje del cliente toca un asunto de {d} y no le has "
                  f"preguntado: pregúntale antes de responder."
                  for d in sin_preguntar(traza, departamentos)
                  if not solo_bloqueos]
        partes += [f"{d} dijo que le faltaba un dato: búscalo con otro departamento "
                   f"y vuelve a preguntarle con él." for d in bloqueados(traza)]
        cifra = None if solo_bloqueos else sin_origen(traza, texto, manuales)
        if cifra:
            partes.append(f"Tu respuesta ({cifra}) no sale de ninguna herramienta ni "
                          f"de ningún manual: comprueba de dónde sale y haz las "
                          f"cuentas con calcular.")
        return " ".join(partes) or None
    return revisar


# --- La disección de las trazas guardadas ----------------------------------------------

def diseccion():
    """Sin modelo: las causas de los 57 fallos del equipo del capítulo 1 (etiquetadas
    a mano) y lo que ve el comprobador en todas sus trazas."""
    trazas = trazas_guardadas("equipo_capitulo1.json")
    etiquetas = {(e["forma"], e["id"]): e for e in trazas_guardadas("etiquetas_capitulo1.json")}
    manuales = "\n".join(tienda.manual(d) for d in DEPARTAMENTOS)
    salida = {}
    for forma, filas in trazas.items():
        causas, vistos, salta = collections.Counter(), collections.Counter(), collections.Counter()
        for fila in filas:
            hallados = avisos(fila["traza"], fila["respuesta"], DEPARTAMENTOS, manuales)
            grupo = "bien" if fila["acierta"] else "mal"
            salta[f"{grupo} · {'con aviso' if hallados else 'sin aviso'}"] += 1
            for tipo in {t for t, _ in hallados}:
                vistos[f"{tipo} · {grupo}"] += 1
            if not fila["acierta"]:
                causa = etiquetas[forma, fila["id"]]["causa"]
                causas[causa] += 1
                vistos[f"causa {causa} · {'vista' if hallados else 'no vista'}"] += 1
        salida[forma] = {"causas": dict(causas), "salta": dict(salta), "vistos": dict(vistos)}
    return salida


def pensamiento_de_grupo():
    """Sin modelo: en los debates del capítulo 5, cuando los tres fallan en la primera
    ronda, cuántas veces fallan con la misma cifra."""
    debates = trazas_guardadas("debates_capitulo5.json")
    salida = {}
    for forma in ("votación de 3", "debate entre todos"):
        cuenta = collections.Counter()
        for semilla in (1, 2, 3):
            for fila in debates[f"{forma} · semilla {semilla}"]:
                cifras = [round(i, 2) for i in fila["importes"][:3] if i is not None]
                bien = sum(abs(c - fila["esperada"]) < 0.011 for c in cifras)
                cuenta[f"{bien} de 3 bien · {'acierta' if fila['acierta'] else 'falla'}"] += 1
                if bien == 0:
                    iguales = max(collections.Counter(cifras).values(), default=0)
                    cuenta[f"todos mal · {iguales} con la misma cifra"] += 1
        salida[forma] = dict(cuenta)
    return salida


# --- El equipo del capítulo 1, con o sin comprobador --------------------------------------

FORMATO = ("Termina siempre tu respuesta con una última línea «RESPUESTA: …» que "
           "contenga solo el dato pedido: un importe en euros (solo la cifra), una "
           "fecha en formato AAAA-MM-DD, «sí» o «no», o la palabra que se pide.")
QUE_HACE = {"ventas": "catálogo, precios, existencias, envíos y pagos",
            "atencion": "clientes (ciudad, datos), pedidos, devoluciones, cambios y "
                        "garantía",
            "taller": "revisiones, reparaciones, tarifas del taller, historial y agenda",
            "alquiler": "alquiler de bicicletas, fianzas, seguros y rutas guiadas",
            "empresas": "compras de flotas, renting y mantenimiento para empresas"}


def presentacion():
    return (f"Ciclos Norte es una tienda de bicicletas de Oviedo. Hoy es "
            f"{tienda.DIA_HOY} ({tienda.HOY}).")


def especialista(departamento):
    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte. "
        f"{presentacion()} Recibes preguntas de la recepción de la tienda y las "
        f"respondes con tus herramientas y con tu manual. Comprueba los datos con las "
        f"herramientas y usa calcular y las herramientas de fechas para las cuentas. "
        f"Responde con los datos concretos que te piden y con lo que hayas averiguado "
        f"que sea útil.\n\n{tienda.manual(departamento)}")
    return equipo.Agente(departamento, instrucciones,
                         tienda.herramientas_de([departamento]), max_pasos=10)


def recepcion(mensaje, traza, revisar=None):
    """La recepción del capítulo 1 que reenvía el mensaje del cliente a cada
    especialista. Con revisar, el comprobador mira su respuesta antes de aceptarla."""
    especialistas = {d: especialista(d) for d in DEPARTAMENTOS}
    lista = "; ".join(f"{d}: {QUE_HACE[d]}" for d in DEPARTAMENTOS)

    @equipo.herramienta(f"Hace una pregunta a un departamento de la tienda y devuelve "
                        f"su respuesta. Departamentos: {lista}.",
                        departamento=f"Uno de: {', '.join(DEPARTAMENTOS)}",
                        pregunta="La pregunta completa, con todos los datos que hagan "
                                 "falta")
    def consultar(departamento, pregunta):
        clave = tienda.normalizar(departamento).strip()
        if clave not in especialistas:
            return {"error": f"Departamento desconocido: usa {', '.join(DEPARTAMENTOS)}."}
        encargo = (f"Mensaje del cliente, tal como llegó: «{mensaje}»\n\n"
                   f"Lo que necesita saber la recepción de tu departamento: "
                   f"{pregunta}\n\nResponde con el resultado completo de tu parte, con "
                   f"las cuentas ya hechas, y con cualquier dato del cliente que hayas "
                   f"consultado y pueda servir a la recepción.")
        respuesta = yield from especialistas[clave].trabajar(encargo, traza)
        return {"departamento": clave, "respuesta": respuesta or "(sin respuesta)"}

    instrucciones = (
        f"Eres la recepción de Ciclos Norte. {presentacion()} No tienes datos propios: "
        f"para responder a un cliente preguntas a los departamentos con consultar (a "
        f"uno o a varios) y juntas sus respuestas. Pásales todos los datos del cliente "
        f"que hagan falta. Usa calcular y las herramientas de fechas para las cuentas. "
        f"{FORMATO}")
    return equipo.Agente(RECEPCION, instrucciones, [consultar] + tienda.COMUNES,
                         max_pasos=12, revisar=revisar)


# Cada forma, con la función que crea su comprobador (None: sin comprobador).
FORMAS = {"sin comprobador": None,
          "con comprobador": revisor,
          "solo bloqueos": functools.partial(revisor, solo_bloqueos=True)}


def probar(modelo, forma, casos, semilla):
    """Todas las consultas a la vez. Para cada una guarda, además del acierto, si el
    comprobador avisó, de qué, y qué respuesta llevaba la recepción antes del aviso."""
    manuales = "\n".join(tienda.manual(d) for d in DEPARTAMENTOS)
    crear = FORMAS[forma]
    revisar = crear(DEPARTAMENTOS, manuales) if crear else None
    trazas = [[] for _ in casos]
    inicio = time.time()
    finales = equipo.ejecutar(modelo, [recepcion(c["peticion"], t, revisar).trabajar(
                                           c["peticion"], t) for c, t in zip(casos, trazas)],
                              temperatura=TEMPERATURA, semilla=semilla)
    filas = []
    for c, final, traza in zip(casos, finales, trazas):
        aviso = next((p for p in traza if p["tipo"] == "aviso"), None)
        antes = None
        if aviso:
            antes = [p["texto"] for p in traza[:traza.index(aviso)]
                     if p["agente"] == RECEPCION and p["tipo"] == "respuesta"][-1]
        filas.append({"id": c["id"], "departamentos": c["deps"], "esperada": c["respuesta"],
                      "respuesta": final, "acierta": tienda.acierta(final, c["respuesta"]),
                      "aviso": aviso["texto"] if aviso else None,
                      "antes_acertaba": tienda.acierta(antes, c["respuesta"]) if aviso else None,
                      **equipo.gasto(traza), "traza": traza})
    print(f"  {forma} (semilla {semilla}): {sum(f['acierta'] for f in filas)}/"
          f"{len(filas)}, {time.time() - inicio:.0f} s", flush=True)
    return filas


def resumen(filas):
    """Aciertos, avisos y lo que pasó con ellos: arreglos (mal antes del aviso y bien
    después) y estropicios (al revés)."""
    avisadas = [f for f in filas if f["aviso"]]
    return {"casos": len(filas), "aciertos": sum(f["acierta"] for f in filas),
            "avisos": len(avisadas),
            "arreglos": sum(f["acierta"] and not f["antes_acertaba"] for f in avisadas),
            "estropicios": sum(f["antes_acertaba"] and not f["acierta"] for f in avisadas),
            "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in filas)}


def main(archivo="resultados.json"):
    preparar()
    print(json.dumps(diseccion(), ensure_ascii=False, indent=1, default=str))
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    casos = tienda.consultas()
    for semilla in (1, 2, 3):
        for forma in FORMAS:
            clave = f"{forma} · semilla {semilla}"
            if clave in resultados:   # ya hecho en otra ejecución
                continue
            filas = probar(modelo, forma, casos, semilla)
            resultados[clave] = {"resumen": resumen(filas), "filas": filas}
            Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False,
                                                indent=1), encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos["resumen"]
        print(f"{clave:32s} {r['aciertos']}/{r['casos']}  avisos {r['avisos']}  "
              f"arreglos {r['arreglos']}  estropicios {r['estropicios']}  "
              f"tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
