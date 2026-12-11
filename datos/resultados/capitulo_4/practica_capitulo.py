"""Capítulo 4: roles y especialización. Los presupuestos del taller con un
generalista, con el especialista del taller, con un personaje, con un procedimiento
y con tres roles estrechos: quien toma los datos, quien decide las condiciones y
quien calcula."""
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
equipo = tienda = calculadora = None        # los módulos comunes, tras preparar()
DEPARTAMENTOS = ["ventas", "atencion", "taller", "alquiler", "empresas"]


def preparar():
    """Los datos de la tienda y los módulos comunes del libro. Si no están (en
    Colab), se descargan del repositorio del libro."""
    global equipo, tienda, calculadora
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
    sys.path.insert(0, str(RAIZ / "datos" / "consultas"))
    equipo = importlib.import_module("equipo")
    tienda = importlib.import_module("tienda")
    calculadora = importlib.import_module("generar_presupuestos")


FORMATO = ("Termina siempre tu respuesta con una última línea «RESPUESTA: …» que "
           "contenga solo el importe en euros (solo la cifra).")


def presentacion():
    return (f"Ciclos Norte es una tienda de bicicletas de Oviedo. Hoy es "
            f"{tienda.DIA_HOY} ({tienda.HOY}).")


def apartados(*numeros):
    """Algunos apartados del manual del taller («## 2. …»)."""
    partes = re.split(r"\n(?=## )", tienda.manual("taller"))
    return "\n\n".join(p for p in partes
                       if any(p.startswith(f"## {n}.") for n in numeros))


# --- Un agente que lo hace todo ------------------------------------------------------

def generalista():
    """El agente solo de la tienda completa: todos los manuales y herramientas."""
    manuales = "\n\n".join(tienda.manual(d) for d in DEPARTAMENTOS)
    return equipo.Agente(
        "generalista",
        f"Eres el asistente de Ciclos Norte. {presentacion()} Respondes a los clientes "
        f"con las herramientas de todos los departamentos y con sus manuales, que "
        f"siguen. Comprueba los datos con las herramientas antes de responder y usa "
        f"calcular y las herramientas de fechas para las cuentas. {FORMATO}\n\n"
        f"{manuales}",
        tienda.herramientas_de(DEPARTAMENTOS), max_pasos=12)


def taller(personaje=""):
    """El especialista del taller del capítulo 1, que responde al cliente. Con
    personaje, unas líneas de historia al estilo de los marcos de roles."""
    return equipo.Agente(
        "taller",
        f"Eres el especialista del taller de Ciclos Norte. {personaje}{presentacion()} "
        f"Das presupuestos a los clientes con tus herramientas y con tu manual. "
        f"Comprueba los datos con las herramientas y usa calcular y las herramientas "
        f"de fechas para las cuentas. {FORMATO}\n\n{tienda.manual('taller')}",
        tienda.herramientas_de(["taller"]), max_pasos=10)


PERSONAJE = ("Te llamas Ramón y eres el mecánico jefe: llevas 25 años arreglando "
             "bicicletas, conoces el manual del taller de memoria y eres famoso por "
             "no equivocarte nunca en un presupuesto. ")


# --- Los criterios de cada rol ----------------------------------------------------------

CAMPOS = ["bicicleta", "tipo", "eléctrica", "comprada aquí", "fecha de entrega",
          "primera revisión ya hecha", "servicio", "trabajos", "velocidades de la cadena",
          "urgente", "recogida en Oviedo", "batería"]
NORMAS = ["revisión gratuita", "descuento de desgaste", "incluido en la completa",
          "garantía", "suplemento eléctrico", "urgencia", "recogida"]


def falta(texto, etiquetas):
    """Las etiquetas que no aparecen en ninguna línea como «etiqueta: …». Se quitan
    las negritas, y vale que la etiqueta lleve algo delante, como «norma: …»."""
    lineas = [tienda.normalizar(l).replace("*", "") for l in texto.splitlines()]
    return [e for e in etiquetas
            if not any(tienda.normalizar(e) + ":" in l for l in lineas)]


def exige(etiquetas, que, con_respuesta=False):
    """Un criterio que comprueba el programa: la respuesta tiene una línea para cada
    etiqueta y, si se pide, la línea RESPUESTA."""
    def revisar(respuesta, traza):
        faltan = falta(respuesta, etiquetas)
        if con_respuesta and "RESPUESTA:" not in respuesta:
            faltan.append("RESPUESTA")
        if faltan:
            return (f"Faltan líneas en {que}: {', '.join(faltan)}. Escribe una línea "
                    f"«nombre: valor» para cada una.")
        return None
    return revisar


FICHA = ("Escribe la ficha con una línea por campo, con la forma «campo: valor», y con "
         "estos campos: " + "; ".join(CAMPOS) + ". En «tipo», urbana, montaña o "
         "carretera; en «trabajos», un trabajo por línea con su cantidad; en «batería», "
         "el porcentaje si se habla de un diagnóstico de batería. Si un dato no consta, "
         "escribe «no consta».")
CONDICIONES = ("Escribe una línea por norma, con el nombre de la norma, dos puntos, sí "
               "o no y por qué, como «urgencia: no, el cliente no tiene prisa». Las "
               "normas son: " + "; ".join(NORMAS) + ".")
PLAZOS = ("Para los plazos, cuenta los días con dias_entre o suma con sumar_dias; seis "
          "meses son hasta el mismo día seis meses después, y la recogida depende del "
          "importe, así que solo dices si el cliente la pide y vive en Oviedo.")
PRESUPUESTO = ("escribe una línea por concepto (servicio, mano de obra de cada "
               "trabajo, piezas, suplementos y recargos) y suma con calcular.")


def toma_de_datos():
    """Rol 1: convierte el mensaje del cliente en una ficha. No sabe de precios."""
    return equipo.Agente(
        "toma de datos",
        f"Eres quien recibe las bicicletas en el taller de Ciclos Norte. "
        f"{presentacion()} Tu único trabajo es rellenar la ficha de entrada con los "
        f"datos que da el cliente, sin calcular precios ni aplicar normas. Si el "
        f"cliente da su nombre, consulta su historial del taller. Copia las fechas en "
        f"formato AAAA-MM-DD. {FICHA}",
        [tienda.historial_taller], max_pasos=4, revisar=exige(CAMPOS, "la ficha"))


def condiciones():
    """Rol 2: decide qué normas del manual se aplican a la ficha. No sabe de
    precios."""
    return equipo.Agente(
        "condiciones",
        f"Eres quien decide las condiciones de cada trabajo en el taller de Ciclos "
        f"Norte. {presentacion()} Recibes la ficha de entrada y decides, norma por "
        f"norma, si se aplica. No calculas el presupuesto. {PLAZOS} {CONDICIONES}\n\n"
        f"{apartados(1, 2, 3, 4)}",
        [tienda.sumar_dias, tienda.dias_entre], max_pasos=6,
        revisar=exige(NORMAS, "las condiciones"))


def presupuestador(vistos=(1, 4)):
    """Rol 3: calcula el presupuesto con la ficha, las condiciones, las tarifas y
    los apartados del manual que se le dan."""
    return equipo.Agente(
        "presupuestador",
        f"Eres quien calcula los presupuestos del taller de Ciclos Norte. "
        f"{presentacion()} Recibes la ficha de entrada y las condiciones que se "
        f"aplican, ya decididas: no las cambies. Consulta las tarifas, {PRESUPUESTO} "
        f"{FORMATO}\n\n{apartados(*vistos)}",
        [tienda.tarifas_taller, tienda.calcular], max_pasos=6,
        revisar=exige([], "el presupuesto", con_respuesta=True))


def tres_roles(mensaje, traza):
    """Los tres roles en cadena. Cada uno ve solo lo que necesita: el mensaje, la
    ficha y las condiciones."""
    ficha = yield from toma_de_datos().trabajar(f"Mensaje del cliente: «{mensaje}»",
                                                traza)
    normas = yield from condiciones().trabajar(f"Ficha de entrada:\n{ficha}", traza)
    return (yield from presupuestador().trabajar(
        f"Mensaje del cliente: «{mensaje}»\n\nFicha de entrada:\n{ficha}\n\n"
        f"Condiciones que se aplican:\n{normas}", traza))


def procedimiento():
    """Un solo agente con el mismo procedimiento y los mismos criterios que los tres
    roles: la base justa."""
    return equipo.Agente(
        "taller",
        f"Eres el especialista del taller de Ciclos Norte. {presentacion()} Das "
        f"presupuestos a los clientes con tus herramientas y con tu manual. Trabajas "
        f"en tres pasos y los escribes todos en tu respuesta. Primero, la ficha de "
        f"entrada con los datos del cliente: si da su nombre, consulta su historial, "
        f"y copia las fechas en formato AAAA-MM-DD. {FICHA} Segundo, las condiciones, "
        f"norma por norma. {PLAZOS} {CONDICIONES} Tercero, el presupuesto: consulta "
        f"las tarifas, {PRESUPUESTO} {FORMATO}\n\n{tienda.manual('taller')}",
        tienda.herramientas_de(["taller"]), max_pasos=12,
        revisar=exige(CAMPOS + NORMAS, "tu respuesta", con_respuesta=True))


FORMAS = {"generalista": lambda m, t: generalista().trabajar(m, t),
          "taller": lambda m, t: taller().trabajar(m, t),
          "taller con personaje": lambda m, t: taller(PERSONAJE).trabajar(m, t),
          "procedimiento": lambda m, t: procedimiento().trabajar(m, t),
          "tres roles": tres_roles}


# --- El experimento y el diagnóstico -------------------------------------------------------

def diagnostico(caso, respuesta):
    """Qué norma explica una respuesta equivocada: la que, olvidada, da el importe
    que ha respondido el agente."""
    valor = tienda.leer_numero(tienda.respuesta_final(respuesta or "") or "")
    if valor is None:
        return "sin respuesta"
    olvidadas = [n for n in calculadora.NORMAS
                 if abs(calculadora.presupuesto(caso, [n]) - valor) < 0.01]
    return olvidadas[0] if olvidadas else "otro error"


def probar(modelo, forma, casos, temperatura=0.0, semilla=None):
    """Todos los presupuestos a la vez con una forma."""
    trazas = [[] for _ in casos]
    inicio = time.time()
    finales = equipo.ejecutar(modelo, [FORMAS[forma](c["peticion"], t)
                                       for c, t in zip(casos, trazas)],
                              temperatura=temperatura, semilla=semilla)
    filas = []
    for c, final, traza in zip(casos, finales, trazas):
        acierta = tienda.acierta(final, c["respuesta"])
        filas.append({"id": c["id"], "esperada": c["respuesta"], "respuesta": final,
                      "acierta": acierta, "normas": c["normas"],
                      "fallo": None if acierta else diagnostico(c["caso"], final),
                      "avisos": sum(t["tipo"] == "aviso" for t in traza),
                      **equipo.gasto(traza), "traza": traza})
    print(f"  {forma}: {sum(f['acierta'] for f in filas)}/{len(filas)}, "
          f"{time.time() - inicio:.0f} s", flush=True)
    return filas


def resumen(filas):
    """Aciertos, fallos por tipo y gasto."""
    fallos = {}
    for f in filas:
        if f["fallo"]:
            fallos[f["fallo"]] = fallos.get(f["fallo"], 0) + 1
    return {"casos": len(filas), "aciertos": sum(f["acierta"] for f in filas),
            "con_normas": sum(f["acierta"] for f in filas if f["normas"]),
            "casos_con_normas": sum(bool(f["normas"]) for f in filas),
            "fallos": fallos,
            "llamadas": round(sum(f["llamadas"] for f in filas) / len(filas), 2),
            "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in filas)}


def main(archivo="resultados.json", semilla=None):
    """Las cinco formas sobre los 30 presupuestos. Con una semilla, con muestreo
    (temperatura 0,7) y con la semilla en el nombre de cada forma."""
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    casos = tienda.consultas("presupuestos.json")
    for forma in FORMAS:
        clave = forma if semilla is None else f"{forma} · semilla {semilla}"
        if clave in resultados:   # ya hecho en otra ejecución
            continue
        filas = probar(modelo, forma, casos,
                       temperatura=0.0 if semilla is None else 0.7,
                       semilla=None if semilla is None else int(semilla))
        resultados[clave] = {"resumen": resumen(filas), "filas": filas}
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for forma, datos in resultados.items():
        r = datos["resumen"]
        print(f"{forma:34s} {r['aciertos']}/{r['casos']}  con normas "
              f"{r['con_normas']}/{r['casos_con_normas']}  llamadas {r['llamadas']}  "
              f"tokens {r['tokens']}  fallos {r['fallos']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
