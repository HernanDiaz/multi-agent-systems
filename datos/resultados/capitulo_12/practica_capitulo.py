"""Capítulo 12: proyecto, un equipo de software multiagente. Las 24 tareas de
programación del banco del libro anterior sobre el repositorio de Ciclos Norte,
resueltas por un agente solo con su banco de trabajo y por un equipo que se construye
paso a paso: un planificador, un programador, un probador y un revisor, con una cola
de trabajo, puntos de control para reanudar y un presupuesto por tarea."""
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
equipo = repo = None                        # los módulos comunes, tras preparar()
TAREAS = ["T01", "T02", "T03", "T04", "T05", "T10", "T11", "T13", "T14", "T15", "T17",
          "T18", "T19", "T20"] + [f"T{n}" for n in range(21, 31)]
MEMORIA = 36_000          # caracteres de conversación: unos 10 000 tokens
PRESUPUESTO = 250_000     # tokens por tarea en la forma con presupuesto


def preparar():
    """Los datos y los módulos comunes del libro. Si no están (en Colab), se
    descargan del repositorio del libro."""
    global equipo, repo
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
    repo = importlib.import_module("herramientas_repo")


# --- Las herramientas, sobre una copia del repositorio ------------------------------

LECTURA = ["listar_archivos", "leer_archivo", "buscar"]
ESCRITURA = ["crear_archivo", "editar"]
PRUEBAS = ["ejecutar_pruebas", "ejecutar_orden"]


def herramientas(banco, nombres):
    """Las herramientas del banco de trabajo como herramientas de un agente. Cada
    una llama a la del libro anterior, que trabaja sobre la copia del repositorio."""
    esquemas = {e["function"]["name"]: e for e in repo.ESQUEMAS}

    def hacer(nombre):
        def usar(**argumentos):
            return banco.llamar(nombre, argumentos)
        usar.__name__, usar.esquema = nombre, esquemas[nombre]
        return usar
    return [hacer(n) for n in nombres]


def ver_cambios_de(espacio):
    """Una herramienta para ver el diff de lo que se ha cambiado hasta ahora."""
    @equipo.herramienta("Muestra los cambios hechos en el repositorio hasta ahora, "
                        "como un diff unificado.")
    def ver_cambios():
        cambios = repo.diferencias(espacio.origen, espacio.carpeta)
        return {"archivos": cambios["cambiados"], "diff": repo.recortar(cambios["diff"])}
    return ver_cambios


def encargo(tarea):
    """La petición de la tienda, el objetivo, las rutas y los criterios."""
    alcance = tarea["alcance"]
    criterios = "\n".join(f"- {c}" for c in alcance["criterios_aceptacion"])
    return (f"{tarea['peticion']}\n\nObjetivo: {alcance['objetivo']}\n"
            f"Archivos que puedes cambiar: {', '.join(alcance['rutas_permitidas'])}\n"
            f"No toques: {', '.join(alcance['rutas_prohibidas'])}\n"
            f"Criterios de aceptación:\n{criterios}")


REPOSITORIO_TEXTO = (
    "Trabajas en el repositorio de Ciclos Norte, una tienda de bicicletas de Oviedo: "
    "un programa de gestión en Python con varios módulos (pedidos, devoluciones, "
    "existencias, facturas, avisos…), sus pruebas en tests/ y unos datos de ejemplo. "
    "Trabaja paso a paso, con una herramienta cada vez. Antes de editar un archivo, "
    "léelo. No cambies nada de datos/ ni borres pruebas que ya existen.")
CIERRE = ("Cuando hayas terminado, responde sin llamar a ninguna herramienta, empezando "
          "por «TERMINADO:» y explicando en una o dos frases qué has cambiado y en qué "
          "archivos. Si no puedes terminar, empieza por «NO TERMINADO:» y explica por "
          "qué.")


# --- El agente solo -------------------------------------------------------------------

def un_agente(tarea, espacio, banco, traza):
    """El agente con su banco de trabajo: todas las herramientas, 30 pasos y una
    memoria que recorta lo que leyó hace tiempo."""
    agente = equipo.Agente(
        "programador",
        f"Eres un agente de programación. {REPOSITORIO_TEXTO} Resuelve la petición: "
        f"localiza el código, cámbialo, añade una prueba en tests/ y ejecuta las "
        f"pruebas hasta que pasen. {CIERRE}",
        herramientas(banco, LECTURA + ESCRITURA + PRUEBAS), max_pasos=30,
        memoria=MEMORIA)
    return (yield from agente.trabajar(encargo(tarea), traza))


# --- Los roles del equipo -------------------------------------------------------------

def planificador(banco):
    """Lee el código sin cambiar nada y escribe el plan."""
    return equipo.Agente(
        "planificador",
        f"Eres quien planifica en un equipo de programación. {REPOSITORIO_TEXTO} No "
        f"cambias nada: lees el código y escribes el plan para el programador. El plan "
        f"dice qué archivos y qué funciones hay que cambiar, qué cambio hay que hacer "
        f"en cada una, qué prueba nueva hay que añadir en tests/ y cómo se comprueba "
        f"cada criterio de aceptación. Termina con el plan, sin llamar a herramientas.",
        herramientas(banco, LECTURA), max_pasos=12, memoria=MEMORIA)


def programador(banco):
    """Cambia el código siguiendo el plan y las notas que le devuelvan."""
    return equipo.Agente(
        "programador",
        f"Eres el programador de un equipo. {REPOSITORIO_TEXTO} Recibes la petición, "
        f"el plan y, si es una segunda vuelta, las notas del revisor. Haz los cambios, "
        f"añade la prueba en tests/ y ejecuta las pruebas hasta que pasen. {CIERRE}",
        herramientas(banco, LECTURA + ESCRITURA + PRUEBAS), max_pasos=24,
        memoria=MEMORIA)


def probador(banco, espacio):
    """Comprueba los criterios uno a uno, sin cambiar nada."""
    return equipo.Agente(
        "probador",
        f"Eres el probador de un equipo de programación. {REPOSITORIO_TEXTO} No "
        f"cambias nada. Mira los cambios con ver_cambios, ejecuta las pruebas y, si "
        f"hace falta, las órdenes permitidas, y comprueba cada criterio de aceptación. "
        f"Escribe una línea por criterio: «CUMPLE» o «NO CUMPLE», y la prueba o la "
        f"orden que lo demuestra.",
        herramientas(banco, LECTURA + PRUEBAS) + [ver_cambios_de(espacio)],
        max_pasos=12, memoria=MEMORIA)


def revisor(banco, espacio):
    """Decide si el cambio se acepta o vuelve al programador."""
    return equipo.Agente(
        "revisor",
        f"Eres el revisor de un equipo de programación. {REPOSITORIO_TEXTO} No "
        f"cambias nada. Recibes la petición y el informe del probador; mira los "
        f"cambios con ver_cambios. Acepta solo si se cumplen todos los criterios, hay "
        f"una prueba nueva, las pruebas pasan y no se ha tocado nada fuera de las "
        f"rutas permitidas. Responde «APROBADO» o «DEVUELTO:» seguido de lo que hay "
        f"que corregir, concreto y breve.",
        herramientas(banco, LECTURA) + [ver_cambios_de(espacio)],
        max_pasos=8, memoria=MEMORIA)


def aprobado(respuesta):
    return bool(re.search(r"\bAPROBADO\b", respuesta or "")) and "DEVUELTO" not in (
        respuesta or "")


# --- El equipo, paso a paso -------------------------------------------------------------

def con_plan(tarea, espacio, banco, traza):
    """Paso 2: un planificador y un programador."""
    plan = yield from planificador(banco).trabajar(encargo(tarea), traza)
    return (yield from programador(banco).trabajar(
        f"{encargo(tarea)}\n\nPlan:\n{plan}", traza))


def a_la_vista(espacio, banco):
    """Los cambios y el resultado de las pruebas, escritos en el mensaje en lugar de
    dejar que el agente decida si los mira."""
    cambios = repo.diferencias(espacio.origen, espacio.carpeta)
    pruebas = banco.llamar("ejecutar_pruebas")
    return cambios["cambiados"], (
        f"\n\nArchivos cambiados: {', '.join(cambios['cambiados']) or 'ninguno'}\n"
        f"Cambios:\n{repo.recortar(cambios['diff'])}\n\nPruebas: "
        f"{pruebas['resultado']} ({pruebas['ejecutadas']} ejecutadas)\n"
        f"{repo.recortar(pruebas['salida'], 1500)}")


def con_revision(tarea, espacio, banco, traza, vueltas=3, presupuesto=None,
                 mostrar=False):
    """Pasos 3 y 4: el programador trabaja; el probador comprueba y el revisor
    decide. Si lo devuelve, el programador vuelve a empezar con el plan y las notas,
    sobre el código como lo dejó (un punto de control). Con presupuesto, el equipo se
    para cuando la tarea ha gastado esos tokens. Con mostrar, el probador y el revisor
    reciben los cambios y las pruebas en el mensaje, y si no hay ningún cambio la
    tarea vuelve al programador sin preguntar a nadie."""
    plan = yield from planificador(banco).trabajar(encargo(tarea), traza)
    notas = ""
    for vuelta in range(1, vueltas + 1):
        respuesta = yield from programador(banco).trabajar(
            f"{encargo(tarea)}\n\nPlan:\n{plan}{notas}", traza)
        cambiados, vista = a_la_vista(espacio, banco) if mostrar else (True, "")
        if not cambiados:          # sin cambios no hay nada que revisar
            decision = "DEVUELTO: no has cambiado ningún archivo."
        else:
            informe = yield from probador(banco, espacio).trabajar(
                f"{encargo(tarea)}\n\nEl programador dice:\n{respuesta}{vista}", traza)
            decision = yield from revisor(banco, espacio).trabajar(
                f"{encargo(tarea)}\n\nInforme del probador:\n{informe}{vista}", traza)
        traza.append({"agente": "equipo", "tipo": "vuelta", "vuelta": vuelta,
                      "aprobado": aprobado(decision)})
        if aprobado(decision):
            return respuesta
        notas = (f"\n\nEs la vuelta {vuelta + 1}. El revisor lo devolvió con estas "
                 f"notas:\n{decision}\n\nEl código está como lo dejaste.")
        gastado = sum(t["tokens_entrada"] + t["tokens_salida"] for t in traza
                      if t["tipo"] == "respuesta")
        if presupuesto and gastado > presupuesto:
            return "NO TERMINADO: se ha acabado el presupuesto de la tarea."
    return "NO TERMINADO: el revisor lo ha devuelto en todas las vueltas."


FORMAS = {"un agente": un_agente,
          "planificador y programador": con_plan,
          "con probador y revisor": con_revision,
          "con presupuesto": lambda t, e, b, tr: con_revision(
              t, e, b, tr, presupuesto=PRESUPUESTO),
          "con los cambios a la vista": lambda t, e, b, tr: con_revision(
              t, e, b, tr, mostrar=True)}


# --- La cola de trabajo y la evaluación --------------------------------------------------

def dice_terminado(respuesta):
    """True si la respuesta final dice que la tarea está hecha."""
    if not (respuesta or "").strip() or re.search(r"NO\s+TERMINADO", respuesta, re.I):
        return False
    return bool(re.search(r"TERMINADO", respuesta))


def resolver(forma, tarea, traza, filas):
    """Un trabajo de la cola: copia el repositorio, deja trabajar a la forma y evalúa
    el resultado con las pruebas ocultas. Borra la copia al terminar."""
    with repo.Espacio() as espacio:
        banco = repo.Herramientas(espacio)
        inicio = time.time()
        respuesta = yield from FORMAS[forma](tarea, espacio, banco, traza)
        evaluacion = repo.evaluar_intento(espacio, tarea)
    terminado = dice_terminado(respuesta)
    filas[tarea["id"]] = {
        "tarea": tarea["id"], "resuelta": evaluacion["resuelta"],
        "dice_terminado": terminado,
        "terminado_falso": terminado and not evaluacion["resuelta"],
        "prohibidos": evaluacion["prohibidos"], "cambiados": evaluacion["cambiados"],
        "respuesta": respuesta, "segundos": round(time.time() - inicio),
        "vueltas": sum(t["tipo"] == "vuelta" for t in traza),
        **equipo.gasto(traza), "traza": traza}


def probar(modelo, forma, resultados, clave, archivo, temperatura=0.0, semilla=None):
    """La cola de trabajo: las tareas pendientes, de ocho en ocho, y se guarda todo
    tras cada lote. Las que ya están en resultados[clave] (de una ejecución que se
    cortó) no se repiten: es el punto de control para reanudar."""
    guardado = resultados.setdefault(clave, {})
    filas = guardado.setdefault("filas", {})
    pendientes = [repo.leer_tarea(t) for t in TAREAS if t not in filas]
    inicio = time.time()
    trabajos = [resolver(forma, t, [], filas) for t in pendientes]
    for lote in range(0, len(trabajos), 8):     # se guarda cada ocho tareas
        equipo.ejecutar(modelo, trabajos[lote:lote + 8], temperatura=temperatura,
                        semilla=semilla)
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    guardado["segundos"] = guardado.get("segundos", 0) + round(time.time() - inicio)
    lista = list(filas.values())
    guardado["resumen"] = {
        "resueltas": sum(f["resuelta"] for f in lista),
        "terminado_falso": sum(f["terminado_falso"] for f in lista),
        "dice_terminado": sum(f["dice_terminado"] for f in lista),
        "llamadas": sum(f["llamadas"] for f in lista),
        "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in lista),
        "segundos": guardado["segundos"]}
    r = guardado["resumen"]
    print(f"  {forma}: {r['resueltas']}/{len(lista)} resueltas, terminado falso "
          f"{r['terminado_falso']}, {r['tokens']} tokens, {r['segundos']} s", flush=True)


def main(archivo="resultados.json", semilla=None):
    """Las cuatro formas sobre las 24 tareas. Con una semilla, con muestreo
    (temperatura 0,7) y con la semilla en el nombre de cada forma."""
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    for forma in FORMAS:
        clave = forma if semilla is None else f"{forma} · semilla {semilla}"
        if len(resultados.get(clave, {}).get("filas", {})) == len(TAREAS):
            continue                       # ya hecha en otra ejecución
        probar(modelo, forma, resultados, clave, archivo,
               temperatura=0.0 if semilla is None else 0.7,
               semilla=None if semilla is None else int(semilla))
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos.get("resumen", {})
        print(f"{clave:36s} resueltas {r.get('resueltas')}/{len(datos['filas'])}  "
              f"terminado falso {r.get('terminado_falso')}  tokens {r.get('tokens')}  "
              f"{r.get('segundos')} s")


if __name__ == "__main__":
    main(*sys.argv[1:])
