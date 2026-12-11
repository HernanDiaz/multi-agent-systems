"""Capítulo 1: por qué varios agentes. Un agente solo frente a un equipo."""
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
    print(f"{len(tienda.consultas())} consultas; departamentos: "
          f"{', '.join(tienda.HERRAMIENTAS)}")


# --- Las instrucciones ---------------------------------------------------------------

FORMATO = ("Termina siempre tu respuesta con una última línea «RESPUESTA: …» que "
           "contenga solo el dato pedido: un importe en euros (solo la cifra), una "
           "fecha en formato AAAA-MM-DD, «sí» o «no», o la palabra que se pide.")


def presentacion():
    return (f"Ciclos Norte es una tienda de bicicletas de Oviedo. Hoy es "
            f"{tienda.DIA_HOY} ({tienda.HOY}).")


def agente_solo(departamentos):
    """Un solo agente con las herramientas y los manuales de todos los
    departamentos."""
    manuales = "\n\n".join(tienda.manual(d) for d in departamentos)
    nombres = ", ".join(tienda.NOMBRES[d] for d in departamentos)
    instrucciones = (
        f"Eres el asistente de Ciclos Norte. {presentacion()} Respondes a los "
        f"clientes con las herramientas de todos los departamentos ({nombres}) y con "
        f"sus manuales, que siguen. Comprueba los datos con las herramientas antes de "
        f"responder y usa calcular y las herramientas de fechas para las cuentas. "
        f"{FORMATO}\n\n{manuales}")
    return equipo.Agente("asistente", instrucciones,
                         tienda.herramientas_de(departamentos), max_pasos=12)


def especialista(departamento):
    """Un agente que solo sabe de su departamento: su manual y sus herramientas."""
    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte. "
        f"{presentacion()} Recibes preguntas de la recepción de la tienda y las "
        f"respondes con tus herramientas y con tu manual. Comprueba los datos con las "
        f"herramientas y usa calcular y las herramientas de fechas para las cuentas. "
        f"Responde con los datos concretos que te piden y con lo que hayas averiguado "
        f"que sea útil.\n\n{tienda.manual(departamento)}")
    return equipo.Agente(departamento, instrucciones,
                         tienda.herramientas_de([departamento]), max_pasos=10)


QUE_HACE = {"ventas": "catálogo, precios, existencias, envíos y pagos",
            "atencion": "clientes (ciudad, datos), pedidos, devoluciones, cambios y "
                        "garantía",
            "taller": "revisiones, reparaciones, tarifas del taller, historial y agenda",
            "alquiler": "alquiler de bicicletas, fianzas, seguros y rutas guiadas",
            "empresas": "compras de flotas, renting y mantenimiento para empresas"}


def recepcion(departamentos, traza, mensaje_cliente=None):
    """La recepción: no tiene datos propios y pregunta a los especialistas con una
    herramienta, consultar, que pone a trabajar al especialista y espera su
    respuesta. Con mensaje_cliente, consultar le pasa además al especialista el
    mensaje original del cliente, tal como llegó."""
    especialistas = {d: especialista(d) for d in departamentos}
    lista = "; ".join(f"{d}: {QUE_HACE[d]}" for d in departamentos)

    @equipo.herramienta(f"Hace una pregunta a un departamento de la tienda y devuelve "
                        f"su respuesta. Departamentos: {lista}.",
                        departamento=f"Uno de: {', '.join(departamentos)}",
                        pregunta="La pregunta completa, con todos los datos que hagan "
                                 "falta")
    def consultar(departamento, pregunta):
        clave = tienda.normalizar(departamento).strip()
        if clave not in especialistas:
            return {"error": f"Departamento desconocido: usa {', '.join(departamentos)}."}
        encargo = pregunta
        if mensaje_cliente:
            encargo = (f"Mensaje del cliente, tal como llegó: «{mensaje_cliente}»\n\n"
                       f"Lo que necesita saber la recepción de tu departamento: "
                       f"{pregunta}\n\nResponde con el resultado completo de tu "
                       f"parte, con las cuentas ya hechas, y con cualquier dato del "
                       f"cliente que hayas consultado y pueda servir a la recepción.")
        respuesta = yield from especialistas[clave].trabajar(encargo, traza)
        return {"departamento": clave, "respuesta": respuesta or "(sin respuesta)"}

    instrucciones = (
        f"Eres la recepción de Ciclos Norte. {presentacion()} No tienes datos propios: "
        f"para responder a un cliente preguntas a los departamentos con consultar (a "
        f"uno o a varios) y juntas sus respuestas. Pásales todos los datos del cliente "
        f"que hagan falta. Usa calcular y las herramientas de fechas para las cuentas. "
        f"{FORMATO}")
    return equipo.Agente("recepcion", instrucciones,
                         [consultar] + tienda.COMUNES, max_pasos=10)


# --- El experimento --------------------------------------------------------------------

def probar(modelo, forma, departamentos, casos, temperatura=0.0, semilla=None):
    """Todas las consultas a la vez, con un agente solo o con el equipo. Devuelve una
    fila por consulta: acierto, respuesta, llamadas al modelo, tokens y traza."""
    trazas = [[] for _ in casos]
    if forma == "solo":
        trabajos = [agente_solo(departamentos).trabajar(c["peticion"], traza)
                    for c, traza in zip(casos, trazas)]
    elif forma == "equipo":
        trabajos = [recepcion(departamentos, traza).trabajar(c["peticion"], traza)
                    for c, traza in zip(casos, trazas)]
    else:   # "equipo con el mensaje"
        trabajos = [recepcion(departamentos, traza, c["peticion"]).trabajar(
                        c["peticion"], traza) for c, traza in zip(casos, trazas)]
    inicio = time.time()
    finales = equipo.ejecutar(modelo, trabajos, temperatura=temperatura, semilla=semilla)
    filas = [{"id": c["id"], "departamentos": c["deps"], "esperada": c["respuesta"],
              "respuesta": final, "acierta": tienda.acierta(final, c["respuesta"]),
              **equipo.gasto(traza), "traza": traza}
             for c, final, traza in zip(casos, finales, trazas)]
    print(f"  {forma} {sum(f['acierta'] for f in filas)}/{len(filas)} aciertos, "
          f"{time.time() - inicio:.0f} s", flush=True)
    return filas


def resumen(filas):
    """Aciertos y gasto, en total y separando las consultas de uno y de varios
    departamentos."""
    def parte(seleccion):
        return {"consultas": len(seleccion),
                "aciertos": sum(f["acierta"] for f in seleccion),
                "llamadas": sum(f["llamadas"] for f in seleccion),
                "tokens": sum(f["tokens_entrada"] + f["tokens_salida"]
                              for f in seleccion)}
    return {"total": parte(filas),
            "un_departamento": parte([f for f in filas if len(f["departamentos"]) == 1]),
            "varios": parte([f for f in filas if len(f["departamentos"]) > 1])}


TIENDAS = {"pequeña": ["ventas", "atencion", "taller"],
           "completa": ["ventas", "atencion", "taller", "alquiler", "empresas"]}


FORMAS = ["solo", "equipo", "equipo con el mensaje"]


def main(archivo="resultados.json"):
    """Las tres formas de trabajar en la tienda pequeña y en la completa."""
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    for nombre, departamentos in TIENDAS.items():
        casos = [c for c in tienda.consultas()
                 if set(c["deps"]) <= set(departamentos)]
        print(f"== Tienda {nombre}: {len(departamentos)} departamentos, "
              f"{len(casos)} consultas")
        for forma in FORMAS:
            if f"{nombre} · {forma}" in resultados:   # ya hecho en otra ejecución
                continue
            filas = probar(modelo, forma, departamentos, casos)
            resultados[f"{nombre} · {forma}"] = {"resumen": resumen(filas),
                                                 "filas": filas}
            Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False,
                                                indent=1), encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos["resumen"]
        print(f"{clave:20s} total {r['total']['aciertos']}/{r['total']['consultas']}"
              f"  uno {r['un_departamento']['aciertos']}/{r['un_departamento']['consultas']}"
              f"  varios {r['varios']['aciertos']}/{r['varios']['consultas']}"
              f"  tokens {r['total']['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
