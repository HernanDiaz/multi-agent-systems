"""Capítulo 3: supervisores y jerarquías. Un supervisor que planifica, reparte el
trabajo en paralelo y revisa, y una jerarquía de dos niveles, frente a la recepción
del capítulo 1 y al agente solo."""
import importlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path.cwd()                           # donde están datos/ y comun_libro/
REPOSITORIO = ("https://github.com/HernanDiaz/multi-agent-systems/"
               "archive/refs/heads/main.zip")
equipo = tienda = None                      # los módulos comunes, tras preparar()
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


# --- Los agentes del capítulo 1 ---------------------------------------------------------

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


def agente_solo():
    """Un solo agente con las herramientas y los manuales de los cinco departamentos."""
    manuales = "\n\n".join(tienda.manual(d) for d in DEPARTAMENTOS)
    instrucciones = (
        f"Eres el asistente de Ciclos Norte. {presentacion()} Respondes a los "
        f"clientes con las herramientas de todos los departamentos y con sus "
        f"manuales, que siguen. Comprueba los datos con las herramientas antes de "
        f"responder y usa calcular y las herramientas de fechas para las cuentas. "
        f"{FORMATO}\n\n{manuales}")
    return equipo.Agente("asistente", instrucciones,
                         tienda.herramientas_de(DEPARTAMENTOS), max_pasos=12)


def especialista(departamento):
    """Un agente que solo sabe de su departamento: su manual y sus herramientas."""
    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte. "
        f"{presentacion()} Recibes tareas de otros agentes de la tienda y las "
        f"resuelves con tus herramientas y con tu manual. Comprueba los datos con las "
        f"herramientas y usa calcular y las herramientas de fechas para las cuentas. "
        f"Responde con los datos concretos que te piden y con lo que hayas averiguado "
        f"que sea útil.\n\n{tienda.manual(departamento)}")
    return equipo.Agente(departamento, instrucciones,
                         tienda.herramientas_de([departamento]), max_pasos=10)


def con_el_mensaje(mensaje, tarea):
    """El encargo de un especialista: el mensaje del cliente y su parte."""
    return (f"Mensaje del cliente, tal como llegó: «{mensaje}»\n\n"
            f"Tu tarea: {tarea}\n\nResponde con el resultado completo de tu parte, "
            f"con las cuentas ya hechas, y con cualquier dato del cliente que hayas "
            f"consultado y pueda servir a los demás.")


def recepcion(mensaje, traza):
    """La recepción del capítulo 1 que pasa el mensaje original: pregunta a los
    departamentos de uno en uno, con consultar."""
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
        respuesta = yield from especialistas[clave].trabajar(
            con_el_mensaje(mensaje, pregunta), traza)
        return {"departamento": clave, "respuesta": respuesta or "(sin respuesta)"}

    instrucciones = (
        f"Eres la recepción de Ciclos Norte. {presentacion()} No tienes datos propios: "
        f"para responder a un cliente preguntas a los departamentos con consultar (a "
        f"uno o a varios) y juntas sus respuestas. Usa calcular y las herramientas de "
        f"fechas para las cuentas. {FORMATO}")
    return equipo.Agente("recepcion", instrucciones,
                         [consultar] + tienda.COMUNES, max_pasos=10)


# --- Repartir en paralelo -------------------------------------------------------------

def solo_su_parte(mensaje, tarea):
    """El encargo acotado de un subordinado: el mensaje del cliente solo como contexto,
    su tarea, y la orden de no hacer la de los demás."""
    return (f"Mensaje del cliente, solo como contexto: «{mensaje}»\n\n"
            f"Tu tarea, y solo ella: {tarea}\n\nNo calcules lo que corresponde a otros "
            f"departamentos ni el total del cliente: de eso se encarga el supervisor. "
            f"Di qué datos del cliente has consultado y qué has dado por supuesto sin "
            f"comprobarlo. Termina con una línea «RESPUESTA: …» con el resultado de tu "
            f"tarea: un importe en euros (solo la cifra), una fecha o el dato pedido.")


def repartidor(subordinados, mensaje, traza):
    """La herramienta repartir: encarga varias tareas a la vez, una por línea con la
    forma «nombre: tarea», y espera a que terminen todas. subordinados relaciona cada
    nombre con una función que crea el trabajo de un subordinado a partir de su
    encargo."""
    lista = "; ".join(f"{n}: {d}" for n, (d, _) in subordinados.items())

    @equipo.herramienta(f"Encarga varias tareas a la vez y devuelve el resultado de "
                        f"cada una. Subordinados: {lista}.",
                        tareas="Una tarea por línea, con la forma «nombre: tarea». "
                               "Cada tarea dice qué dato exacto se necesita.")
    def repartir(tareas):
        pedidas = {}                     # una tarea por subordinado, aunque pida varias
        for linea in tareas.splitlines():
            if ":" not in linea:
                continue
            nombre, tarea = linea.split(":", 1)
            clave = tienda.normalizar(nombre).strip(" -*·")
            if clave not in subordinados:
                return {"error": f"«{nombre.strip()}» no es un subordinado: usa "
                                 f"{', '.join(subordinados)}."}
            pedidas[clave] = f"{pedidas[clave]}; {tarea.strip()}" if clave in pedidas \
                else tarea.strip()
        if not pedidas:
            return {"error": "Escribe una tarea por línea: «nombre: tarea»."}
        trabajos = [subordinados[clave][1](solo_su_parte(mensaje, tarea), traza)
                    for clave, tarea in pedidas.items()]
        respuestas = yield from equipo.en_paralelo(trabajos)
        return [{"subordinado": clave, "tarea": tarea,
                 "resultado": tienda.respuesta_final(respuesta) or "(sin resultado)",
                 "explicacion": respuesta or "(sin respuesta)"}
                for (clave, tarea), respuesta in zip(pedidas.items(), respuestas)]
    return repartir


PASOS = (
    "Trabajas así. Primero, divide el mensaje del cliente en tareas, una por "
    "subordinado, y encárgalas todas a la vez con una sola llamada a repartir. ")
REVISION = (
    "Después, revisa cada respuesta antes de usarla: ¿responde exactamente a su tarea, "
    "con el importe o el dato concreto? ¿Da por supuesto algo que otro subordinado "
    "podría comprobar, como la ciudad del cliente o lo que compró? Si alguna falla, "
    "vuelve a encargar con repartir solo esa, diciendo qué falta o qué hay que "
    "comprobar. ")
JUNTAR = "Al final, junta los resultados con calcular y responde con el desglose. "


def supervisor(mensaje, traza, revisa=True, puesto="supervisor de atención al cliente"):
    """Un supervisor que planifica, reparte el trabajo a los especialistas en
    paralelo y, si revisa=True, revisa cada respuesta antes de juntarlas. puesto es
    el nombre de su cargo en las instrucciones."""
    subordinados = {d: (QUE_HACE[d], lambda encargo, traza, d=d:
                        especialista(d).trabajar(encargo, traza))
                    for d in DEPARTAMENTOS}
    instrucciones = (
        f"Eres el {puesto} de Ciclos Norte. {presentacion()} "
        f"No tienes datos propios: el trabajo lo hacen los especialistas de cada "
        f"departamento. {PASOS}{REVISION if revisa else ''}{JUNTAR}{FORMATO}")
    return equipo.Agente("supervisor", instrucciones,
                         [repartidor(subordinados, mensaje, traza)] + tienda.COMUNES,
                         max_pasos=10)


AREAS = {"comercial": ["ventas", "alquiler", "empresas"],
         "posventa": ["atencion", "taller"]}


def jefe(area, mensaje, traza):
    """Un jefe de área: reparte entre los especialistas de su área y revisa."""
    departamentos = AREAS[area]
    subordinados = {d: (QUE_HACE[d], lambda encargo, traza, d=d:
                        especialista(d).trabajar(encargo, traza))
                    for d in departamentos}
    instrucciones = (
        f"Eres el jefe del área {area} de Ciclos Norte ({', '.join(departamentos)}). "
        f"{presentacion()} Recibes tareas del supervisor y las resuelves con los "
        f"especialistas de tu área. {PASOS}{REVISION}Al final, junta los resultados "
        f"con calcular y responde al supervisor con el total de tu área y el desglose.")
    return equipo.Agente(f"jefe {area}", instrucciones,
                         [repartidor(subordinados, mensaje, traza)] + tienda.COMUNES,
                         max_pasos=10)


def jerarquia(mensaje, traza):
    """Dos niveles: el supervisor reparte entre dos jefes de área, y cada jefe entre
    sus especialistas."""
    subordinados = {
        area: (f"jefe del área {area}: {'; '.join(QUE_HACE[d] for d in deps)}",
               lambda encargo, traza, area=area:
               jefe(area, mensaje, traza).trabajar(encargo, traza))
        for area, deps in AREAS.items()}
    instrucciones = (
        f"Eres el supervisor de atención al cliente de Ciclos Norte. {presentacion()} "
        f"No tienes datos propios: el trabajo lo hacen dos jefes de área, cada uno "
        f"con sus especialistas. {PASOS}{REVISION}{JUNTAR}{FORMATO}")
    return equipo.Agente("supervisor", instrucciones,
                         [repartidor(subordinados, mensaje, traza)] + tienda.COMUNES,
                         max_pasos=10)


# --- El experimento --------------------------------------------------------------------

def contar_rondas(trabajo, cuenta):
    """Deja pasar las peticiones de un trabajo y cuenta cuántas veces espera al
    modelo: las rondas, el camino más largo del trabajo."""
    respuesta = None
    try:
        while True:
            peticion = trabajo.send(respuesta)
            cuenta.append(1)
            respuesta = yield peticion
    except StopIteration as fin:
        return fin.value


FORMAS = {"solo": lambda m, t: agente_solo().trabajar(m, t),
          "recepción": lambda m, t: recepcion(m, t).trabajar(m, t),
          "supervisor sin revisar": lambda m, t: supervisor(m, t, revisa=False)
          .trabajar(m, t),
          "supervisor": lambda m, t: supervisor(m, t).trabajar(m, t),
          "jerarquía": lambda m, t: jerarquia(m, t).trabajar(m, t),
          "supervisor de la tienda": lambda m, t: supervisor(
              m, t, revisa=False, puesto="supervisor").trabajar(m, t)}


def casos():
    """Los 20 encargos de varias partes y las 23 consultas de varios
    departamentos."""
    encargos = tienda.consultas("encargos.json")
    varias = [c for c in tienda.consultas() if len(c["deps"]) > 1]
    return encargos + varias


def probar(modelo, forma, lista, temperatura=0.0, semilla=None):
    """Todos los casos a la vez con una forma. Una fila por caso: acierto,
    llamadas, tokens, rondas y traza."""
    trazas = [[] for _ in lista]
    rondas = [[] for _ in lista]
    trabajos = [contar_rondas(FORMAS[forma](c["peticion"], traza), cuenta)
                for c, traza, cuenta in zip(lista, trazas, rondas)]
    inicio = time.time()
    finales = equipo.ejecutar(modelo, trabajos, temperatura=temperatura,
                              semilla=semilla)
    filas = [{"id": c["id"], "departamentos": c["deps"], "esperada": c["respuesta"],
              "respuesta": final, "acierta": tienda.acierta(final, c["respuesta"]),
              "rondas": len(cuenta), **equipo.gasto(traza), "traza": traza}
             for c, final, traza, cuenta in zip(lista, finales, trazas, rondas)]
    print(f"  {forma}: {sum(f['acierta'] for f in filas)}/{len(filas)} aciertos, "
          f"{time.time() - inicio:.0f} s", flush=True)
    return filas


def resumen(filas):
    """Aciertos, llamadas, tokens y rondas, en los encargos y en las consultas."""
    def parte(seleccion):
        n = len(seleccion) or 1
        return {"casos": len(seleccion),
                "aciertos": sum(f["acierta"] for f in seleccion),
                "llamadas": round(sum(f["llamadas"] for f in seleccion) / n, 2),
                "tokens": sum(f["tokens_entrada"] + f["tokens_salida"]
                              for f in seleccion),
                "rondas": round(sum(f["rondas"] for f in seleccion) / n, 2)}
    return {"total": parte(filas),
            "encargos": parte([f for f in filas if f["id"].startswith("E")]),
            "consultas": parte([f for f in filas if f["id"].startswith("C")])}


def main(archivo="resultados.json", *formas):
    """Las formas de trabajar sobre los encargos y las consultas de varios
    departamentos."""
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    lista = casos()
    for forma in formas or FORMAS:
        if forma in resultados:   # ya hecho en otra ejecución
            continue
        filas = probar(modelo, forma, lista)
        resultados[forma] = {"resumen": resumen(filas), "filas": filas}
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for forma, datos in resultados.items():
        r = datos["resumen"]
        print(f"{forma:24s} encargos {r['encargos']['aciertos']}/{r['encargos']['casos']}"
              f"  consultas {r['consultas']['aciertos']}/{r['consultas']['casos']}"
              f"  llamadas {r['total']['llamadas']}  rondas {r['total']['rondas']}"
              f"  tokens {r['total']['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
