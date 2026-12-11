"""Capítulo 2: comunicación y protocolos. Tarjetas de agente y mensajes con tipo."""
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
DEPARTAMENTOS = ["ventas", "atencion", "taller", "alquiler", "empresas"]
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


def tarjetas(con_ejemplos=True):
    """Las tarjetas de los departamentos: qué sabe hacer cada agente, qué necesita
    que le digan y qué no hace. Sin ejemplos, cada habilidad queda solo con su
    nombre y su descripción."""
    ruta = tienda.DATOS / "tarjetas.json"
    texto = json.loads(ruta.read_text(encoding="utf-8"))
    if not con_ejemplos:
        for tarjeta in texto.values():
            for habilidad in tarjeta["habilidades"]:
                del habilidad["ejemplos"]
    return texto


# --- Las instrucciones ---------------------------------------------------------------

FORMATO = ("Termina siempre tu respuesta con una última línea «RESPUESTA: …» que "
           "contenga solo el dato pedido: un importe en euros (solo la cifra), una "
           "fecha en formato AAAA-MM-DD, «sí» o «no», o la palabra que se pide.")
PRESENTACION = ("Ciclos Norte es una tienda de bicicletas de Oviedo. Hoy es "
                "jueves 8 de octubre de 2026 (2026-10-08).")
QUE_HACE = {"ventas": "catálogo, precios, existencias, envíos y pagos",
            "atencion": "clientes (ciudad, datos), pedidos, devoluciones, cambios y "
                        "garantía",
            "taller": "revisiones, reparaciones, tarifas del taller, historial y agenda",
            "alquiler": "alquiler de bicicletas, fianzas, seguros y rutas guiadas",
            "empresas": "compras de flotas, renting y mantenimiento para empresas"}


def encargo_para(departamento, mensaje_cliente, necesito, datos=""):
    """Lo que recibe un especialista: el mensaje original del cliente y lo que
    necesita la recepción de su departamento (capítulo 1)."""
    texto = (f"Mensaje del cliente, tal como llegó: «{mensaje_cliente}»\n\n"
             f"Lo que necesita saber la recepción de tu departamento: {necesito}")
    if datos:
        texto += f"\n\nDatos que la recepción ya conoce: {datos}"
    return texto


# --- Antes: texto libre ----------------------------------------------------------------

def especialista_libre(departamento):
    """El especialista del capítulo 1: responde en texto libre."""
    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte. "
        f"{PRESENTACION} Recibes preguntas de la recepción de la tienda y las "
        f"respondes con tus herramientas y con tu manual. Comprueba los datos con las "
        f"herramientas y usa calcular y las herramientas de fechas para las cuentas. "
        f"Responde con el resultado completo de tu parte, con las cuentas ya hechas, y "
        f"con cualquier dato del cliente que hayas consultado y pueda servir a la "
        f"recepción.\n\n{tienda.manual(departamento)}")
    return equipo.Agente(departamento, instrucciones,
                         tienda.herramientas_de([departamento]), max_pasos=10)


def recepcion_libre(mensaje, traza, con_tarjetas=False, con_ejemplos=True,
                    con_limites=False, campos=("necesita", "no_hace")):
    """La recepción del capítulo 1, con el mensaje original. Con tarjetas, conoce a
    los departamentos por sus tarjetas en lugar de por una línea de descripción.
    Con límites, la línea de cada departamento lleva además los campos de su
    tarjeta que dicen qué necesita y qué no hace (o los que diga campos)."""
    especialistas = {d: especialista_libre(d) for d in DEPARTAMENTOS}

    @equipo.herramienta("Hace una pregunta a un departamento de la tienda y devuelve "
                        "su respuesta.",
                        departamento=f"Uno de: {', '.join(DEPARTAMENTOS)}",
                        pregunta="Lo que necesitas saber de ese departamento")
    def consultar(departamento, pregunta):
        clave = tienda.normalizar(departamento).strip()
        if clave not in especialistas:
            return {"error": f"Departamento desconocido: usa {', '.join(DEPARTAMENTOS)}."}
        respuesta = yield from especialistas[clave].trabajar(
            encargo_para(clave, mensaje, pregunta), traza)
        return {"departamento": clave, "respuesta": respuesta or "(sin respuesta)"}

    instrucciones = instrucciones_recepcion(con_tarjetas, con_ejemplos=con_ejemplos,
                                            con_limites=con_limites, campos=campos)
    return equipo.Agente("recepcion", instrucciones,
                         [consultar] + tienda.COMUNES, max_pasos=10)


def instrucciones_recepcion(con_tarjetas, con_protocolo=False, con_ejemplos=True,
                            con_limites=False, campos=("necesita", "no_hace")):
    """Las instrucciones de la recepción, con una línea por departamento (con o sin
    sus límites) o con sus tarjetas, y con o sin las reglas del protocolo."""
    if con_tarjetas:
        quien = ("Las tarjetas de los departamentos dicen qué sabe hacer cada uno, qué "
                 "necesita que le digas y qué no hace:\n\n"
                 + json.dumps(tarjetas(con_ejemplos), ensure_ascii=False, indent=1))
    elif con_limites:
        nombres = {"necesita": "Necesita", "no_hace": "No hace"}
        quien = "Departamentos:\n" + "\n".join(
            f"- {d}: {QUE_HACE[d]}. " + " ".join(f"{nombres[c]}: {t[c]}" for c in campos)
            for d, t in tarjetas().items())
    else:
        quien = "Departamentos: " + "; ".join(f"{d}: {QUE_HACE[d]}"
                                              for d in DEPARTAMENTOS) + "."
    herramienta = "pedir" if con_protocolo else "consultar"
    texto = (f"Eres la recepción de Ciclos Norte. {PRESENTACION} No tienes datos "
             f"propios: para responder a un cliente preguntas a los departamentos con "
             f"{herramienta} (a uno o a varios) y juntas sus respuestas. Usa calcular y "
             f"las herramientas de fechas para las cuentas. {FORMATO}\n\n{quien}")
    if con_protocolo:
        texto += PROTOCOLO_RECEPCION
    return texto


# --- Después: mensajes con tipo ----------------------------------------------------------

PROTOCOLO_RECEPCION = """

Protocolo de mensajes. Pides con pedir(departamento, necesito, datos): en «necesito»,
el dato exacto que quieres y en qué forma (un importe total con IVA, una fecha, sí o
no…); en «datos», todo lo que ya sabes y le sirve. Cada departamento te contesta con
un mensaje de uno de estos tipos:
- «informar»: trae el resultado, su desglose, los datos del cliente que ha consultado
  y los supuestos que ha hecho. Revisa los supuestos: si alguno lo puede comprobar
  otro departamento, pregúntaselo.
- «no_puedo»: dice el motivo, qué le falta y quién lo tiene. Pídeselo a ese
  departamento (o, si lo tiene el cliente, búscalo en su mensaje) y vuelve a pedir.
- «no_entendido»: tu petición no seguía el protocolo; corrígela."""

PROTOCOLO_ESPECIALISTA = """

Protocolo de mensajes. Tu respuesta final a la recepción es un mensaje con uno de estos
dos tipos, con un campo por línea y sin nada más.
Si puedes darle lo que necesita:
TIPO: informar
RESULTADO: solo el dato pedido, con las cuentas hechas
DESGLOSE: cómo lo has calculado
DATOS DEL CLIENTE: lo que hayas consultado del cliente que pueda servir
SUPUESTOS: lo que has dado por hecho sin comprobarlo, o «ninguno»
Si te falta un dato que no puedes consultar tú:
TIPO: no_puedo
MOTIVO: por qué no puedes
FALTA: el dato que te falta
QUIEN: el departamento que tiene ese dato, o «cliente»"""

CAMPOS = {"informar": ["resultado", "desglose", "datos del cliente", "supuestos"],
          "no_puedo": ["motivo", "falta", "quien"]}


def leer_mensaje(texto):
    """Los campos de un mensaje del protocolo («CAMPO: valor», uno por línea), o la
    lista de lo que le falta para serlo."""
    campos = {}
    for linea in (texto or "").splitlines():
        nombre, dos_puntos, valor = linea.strip(" *-").partition(":")
        if dos_puntos:
            campos[tienda.normalizar(nombre.strip(" *"))] = valor.strip(" *")
    tipo = campos.get("tipo", "").replace(" ", "_").lower()
    if tipo not in CAMPOS:
        return None, ["TIPO (informar o no_puedo)"]
    faltan = [c.upper() for c in CAMPOS[tipo] if not campos.get(c)]
    if faltan:
        return None, faltan
    return {"tipo": tipo, **{c: campos[c] for c in CAMPOS[tipo]}}, []


def especialista_protocolo(departamento):
    """Un especialista que contesta con un mensaje con tipo. La puerta revisar
    comprueba el formato y, si falla, le dice exactamente qué campo falta. Tampoco
    deja decir no_puedo por un dato que tiene el propio departamento."""
    def revisar(respuesta, traza):
        mensaje, faltan = leer_mensaje(respuesta)
        if faltan:
            return (f"Tu mensaje no sigue el protocolo: falta {', '.join(faltan)}. "
                    f"Escríbelo otra vez con el formato del protocolo, un campo por "
                    f"línea.")
        if mensaje["tipo"] == "no_puedo" and departamento in tienda.normalizar(
                mensaje["quien"]):
            return ("Dices que el dato lo tiene tu propio departamento: búscalo con tus "
                    "herramientas y contesta. Solo puedes decir no_puedo si el dato lo "
                    "tiene otro departamento o el cliente.")
        return None

    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte. "
        f"{PRESENTACION} Recibes peticiones de la recepción de la tienda y las "
        f"respondes con tus herramientas y con tu manual. Comprueba los datos con las "
        f"herramientas y usa calcular y las herramientas de fechas para las cuentas."
        f"{PROTOCOLO_ESPECIALISTA}\n\n{tienda.manual(departamento)}")
    return equipo.Agente(departamento, instrucciones,
                         tienda.herramientas_de([departamento]), max_pasos=10,
                         revisar=revisar)


def recepcion_protocolo(mensaje, traza, con_ejemplos=True):
    """La recepción con tarjetas y mensajes con tipo. Cada petición crea un
    especialista nuevo, con su buzón, y devuelve el mensaje que ha dejado."""

    @equipo.herramienta("Pide algo a un departamento según el protocolo y devuelve su "
                        "mensaje de respuesta.",
                        departamento=f"Uno de: {', '.join(DEPARTAMENTOS)}",
                        necesito="El dato exacto que necesitas y en qué forma",
                        datos="Lo que ya sabes y le sirve al departamento")
    def pedir(departamento, necesito, datos):
        clave = tienda.normalizar(departamento).strip()
        if clave not in DEPARTAMENTOS:
            return {"tipo": "no_entendido",
                    "motivo": f"Departamento desconocido: usa {', '.join(DEPARTAMENTOS)}."}
        if not str(necesito).strip():
            return {"tipo": "no_entendido", "motivo": "Falta «necesito»."}
        texto = yield from especialista_protocolo(clave).trabajar(
            encargo_para(clave, mensaje, necesito, datos), traza)
        recibido, _ = leer_mensaje(texto)
        return {"de": clave, **(recibido or {"tipo": "no_puedo",
                                             "motivo": "El departamento no ha contestado.",
                                             "falta": "desconocido",
                                             "quien": "desconocido"})}

    return equipo.Agente("recepcion", instrucciones_recepcion(True, True, con_ejemplos),
                         [pedir] + tienda.COMUNES, max_pasos=12)


# --- El experimento --------------------------------------------------------------------

FORMAS = {"texto libre": lambda m, t: recepcion_libre(m, t),
          "con tarjetas": lambda m, t: recepcion_libre(m, t, con_tarjetas=True),
          "tarjetas sin ejemplos": lambda m, t: recepcion_libre(m, t, con_tarjetas=True,
                                                               con_ejemplos=False),
          "texto con límites": lambda m, t: recepcion_libre(m, t, con_limites=True),
          "tarjetas y protocolo": recepcion_protocolo}


def encaminamiento(traza, necesarios):
    """A qué departamentos ha preguntado la recepción, si están todos los necesarios
    y cuántas peticiones fueron a departamentos que no hacían falta."""
    preguntados = [tienda.normalizar(t["argumentos"].get("departamento", "")).strip()
                   for t in traza if t["tipo"] == "herramienta"
                   and t["agente"] == "recepcion" and t["nombre"] in ("consultar", "pedir")]
    return {"preguntados": preguntados,
            "todos_los_necesarios": set(necesarios) <= set(preguntados),
            "innecesarias": sum(d not in necesarios for d in preguntados)}


def probar(modelo, forma, casos, temperatura=0.0, semilla=None):
    """Todas las consultas a la vez con una forma de comunicarse. Devuelve una fila
    por consulta: acierto, encaminamiento, llamadas, tokens y traza."""
    trazas = [[] for _ in casos]
    trabajos = [FORMAS[forma](c["peticion"], traza).trabajar(c["peticion"], traza)
                for c, traza in zip(casos, trazas)]
    inicio = time.time()
    finales = equipo.ejecutar(modelo, trabajos, temperatura=temperatura, semilla=semilla)
    filas = [{"id": c["id"], "departamentos": c["deps"], "esperada": c["respuesta"],
              "respuesta": final, "acierta": tienda.acierta(final, c["respuesta"]),
              **encaminamiento(traza, c["deps"]), **equipo.gasto(traza), "traza": traza}
             for c, final, traza in zip(casos, finales, trazas)]
    print(f"  {forma}: {sum(f['acierta'] for f in filas)}/{len(filas)} aciertos, "
          f"{time.time() - inicio:.0f} s", flush=True)
    return filas


def resumen(filas):
    """Aciertos, encaminamiento y gasto, en total y en las consultas de varios
    departamentos."""
    def parte(s):
        return {"consultas": len(s), "aciertos": sum(f["acierta"] for f in s),
                "todos_los_necesarios": sum(f["todos_los_necesarios"] for f in s),
                "innecesarias": sum(f["innecesarias"] for f in s),
                "llamadas": sum(f["llamadas"] for f in s),
                "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in s)}
    return {"total": parte(filas),
            "varios": parte([f for f in filas if len(f["departamentos"]) > 1])}


def main(archivo="resultados.json", semilla=None):
    """Las tres formas de comunicarse con las 61 consultas de la tienda completa. Con
    una semilla, las repite con muestreo (temperatura 0,7)."""
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    casos = tienda.consultas()
    for forma in FORMAS:
        clave = forma if semilla is None else f"{forma} · semilla {semilla}"
        if clave in resultados:   # ya hecho en otra ejecución
            continue
        filas = (probar(modelo, forma, casos) if semilla is None else
                 probar(modelo, forma, casos, temperatura=0.7, semilla=int(semilla)))
        resultados[clave] = {"resumen": resumen(filas), "filas": filas}
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for forma, datos in resultados.items():
        r = datos["resumen"]
        print(f"{forma:22s} {r['total']['aciertos']}/{r['total']['consultas']}  "
              f"varios {r['varios']['aciertos']}/{r['varios']['consultas']}  "
              f"necesarios {r['total']['todos_los_necesarios']}  "
              f"innecesarias {r['total']['innecesarias']}  tokens {r['total']['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
