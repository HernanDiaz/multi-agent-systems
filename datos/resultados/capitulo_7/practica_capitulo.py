"""Capítulo 7: conversación en grupo y traspasos. Un cliente escribe dos mensajes
seguidos, cada uno de un departamento distinto. Medimos dos cosas: quién contesta
cada mensaje (por turnos fijos, lo elige un moderador o se lo pasa un agente a otro)
y qué se lleva el agente que recibe el caso (solo el mensaje, toda la conversación,
una nota de traspaso o lo que su compañero consultó con las herramientas). La
referencia es el cliente que escribe los dos mensajes juntos."""
import importlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path.cwd()                           # donde están datos/ y comun_libro/
REPOSITORIO = ("https://github.com/HernanDiaz/multi-agent-systems/"
               "archive/refs/heads/main.zip")
equipo = tienda = None                      # los módulos comunes, tras preparar()
TEMPERATURA = 0.7
RUEDA = ["atencion", "ventas", "taller", "alquiler", "empresas"]
AMBITOS = {"atencion": "pedidos ya hechos, entregas, devoluciones, garantías y datos "
                       "del cliente",
           "ventas": "compras nuevas, precios, existencias y gastos de envío",
           "taller": "revisiones, reparaciones y presupuestos del taller",
           "alquiler": "alquiler de bicicletas y rutas guiadas",
           "empresas": "contratos y flotas de las empresas"}
YA_LO_DIJE = ("Ya os he dado todos mis datos antes, en esta misma conversación. No "
              "tengo nada más que añadir.")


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


# --- Los especialistas ------------------------------------------------------------------

def ambito(departamento):
    """Qué atiende cada departamento, para que el especialista sepa qué no es suyo."""
    otros = "; ".join(f"{d}: {AMBITOS[d]}" for d in RUEDA if d != departamento)
    return (f" Tu departamento solo atiende {AMBITOS[departamento]}. Los demás "
            f"departamentos atienden lo suyo ({otros}).")


def especialista(departamento, extra="", herramientas=(), revisar=None):
    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte, una "
        f"tienda de bicicletas de Oviedo. Hoy es {tienda.DIA_HOY} ({tienda.HOY}). "
        f"Atiendes a un cliente por chat. Comprueba los datos con tus herramientas y usa "
        f"calcular y las herramientas de fechas para las cuentas. Si te falta un dato "
        f"que no puedes consultar, pregúntaselo al cliente y no escribas la línea "
        f"RESPUESTA. Si respondes, termina con una última línea «RESPUESTA: …» que "
        f"contenga solo el dato pedido (una cifra en euros, una fecha, sí o no).{extra}"
        f"\n\n{tienda.manual(departamento)}")
    return equipo.Agente(departamento,
                         instrucciones, tienda.herramientas_de([departamento]) +
                         list(herramientas), max_pasos=10, revisar=revisar)


def conversacion(historia):
    """Lo que se ha dicho hasta ahora, como texto: solo los mensajes, no las
    herramientas que ha usado cada agente."""
    return "\n".join(f"{quien}: {texto}" for quien, texto in historia)


def con_historia(historia, mensaje):
    if not historia:
        return f"Mensaje del cliente: «{mensaje}»"
    return (f"Conversación hasta ahora:\n{conversacion(historia)}\n\n"
            f"Nuevo mensaje del cliente: «{mensaje}»")


def atender(agente, encargo, traza, notas, texto=None):
    """Un agente contesta (o ya ha contestado, si se da texto). Si pregunta algo en
    vez de responder (no hay línea RESPUESTA), el cliente le dice que ya lo dijo
    todo y el agente vuelve a intentarlo una vez, con la pregunta y la contestación
    a la vista."""
    if texto is None:
        texto = yield from agente.trabajar(encargo, traza)
    if "RESPUESTA:" not in (texto or "").upper() and "transferido" not in notas:
        notas["repreguntas"] = notas.get("repreguntas", 0) + 1
        encargo += f"\n\nTú le preguntaste: «{texto}»\nEl cliente: «{YA_LO_DIJE}»"
        texto = yield from agente.trabajar(encargo, traza)
    return texto


# --- Quién habla después ------------------------------------------------------------------

def rueda(caso, traza, que="conversacion", orden=RUEDA):
    """Turnos fijos: los departamentos, siempre en el mismo orden, leen el mensaje y
    contesta el primero al que le toca; los demás dicen PASO."""
    historia, notas = [], {"inutiles": 0, "quien": []}
    for turno in caso["turnos"]:
        for departamento in orden:
            agente = especialista(
                departamento, ambito(departamento) + " Si el nuevo mensaje no es de tu "
                "departamento, responde solo con la palabra PASO, sin línea RESPUESTA, "
                "aunque creas saber la respuesta.")
            encargo = con_historia(historia, turno["mensaje"])
            texto = yield from agente.trabajar(encargo, traza)
            if (texto or "").strip().upper().startswith("PASO"):
                notas["inutiles"] += 1
                continue
            texto = yield from atender(agente, encargo, traza, notas, texto)
            break
        notas["quien"].append(departamento)
        historia += [("Cliente", turno["mensaje"]), (tienda.NOMBRES[departamento], texto)]
    return texto, notas


def moderador(caso, traza, que="conversacion", extra=""):
    """Un moderador lee la conversación y elige qué departamento contesta. Si cambia
    de departamento, «que» es lo que se lleva el nuevo: el mensaje, la conversación,
    una nota del que lo llevaba o la conversación con lo que consultó."""
    historia, notas = [], {"inutiles": 0, "quien": []}
    lista = ", ".join(RUEDA)
    for turno in caso["turnos"]:
        elige = equipo.Agente(
            "moderador",
            f"Moderas el chat de atención de Ciclos Norte, una tienda de bicicletas. "
            f"Los departamentos son: {lista}. Lee la conversación y el nuevo mensaje del "
            f"cliente y responde solo con el nombre del departamento que debe "
            f"contestarlo.{extra}", max_pasos=1)
        encargo = con_historia(historia, turno["mensaje"])
        nombre = yield from elige.trabajar(encargo, traza)
        departamento = next((d for d in RUEDA if d in (nombre or "").lower()), "atencion")
        anterior = notas["quien"][-1] if notas["quien"] else departamento
        if departamento != anterior and que == "mensaje":
            encargo = f"Mensaje del cliente: «{turno['mensaje']}»"
        elif departamento != anterior and que == "nota":
            nota = yield from escribir_nota(anterior, departamento, encargo, traza)
            encargo = (f"Nota de traspaso de tu compañero:\n{nota}\n\n"
                       f"Mensaje del cliente: «{turno['mensaje']}»")
        elif departamento != anterior and que == "datos":
            encargo = (f"Lo que consultó tu compañero con sus herramientas:\n"
                       f"{consultado(traza)}\n\n{encargo}")
        notas["quien"].append(departamento)
        texto = yield from atender(especialista(departamento), encargo, traza, notas)
        historia += [("Cliente", turno["mensaje"]), (tienda.NOMBRES[departamento], texto)]
    return texto, notas


def un_mensaje(caso, traza):
    """La referencia: el cliente escribe los dos mensajes juntos al departamento que
    debe contestar la pregunta final. Sin turnos ni traspasos, nada se pierde."""
    departamento = caso["turnos"][1]["departamento"]
    notas = {"inutiles": 0, "quien": [departamento]}
    mensaje = " ".join(turno["mensaje"] for turno in caso["turnos"])
    texto = yield from atender(especialista(departamento),
                               f"Mensaje del cliente: «{mensaje}»", traza, notas)
    return texto, notas


def consultado(traza):
    """Los resultados de las herramientas que han usado los especialistas hasta ahora,
    tal como salieron: datos comprobados de verdad, sin que nadie los resuma."""
    return "\n".join(f"{t['nombre']}({json.dumps(t['argumentos'], ensure_ascii=False)})"
                     f" → {json.dumps(t['resultado'], ensure_ascii=False)}"
                     for t in traza if t["tipo"] == "herramienta")


def escribir_nota(departamento, destino, encargo, traza):
    """El que llevaba el caso no contesta el mensaje nuevo: lo traspasa a destino
    con la nota. Si no llega a usar la herramienta, el otro no recibe nota."""
    buzon = {}
    agente = especialista(
        departamento, f" El moderador ha decidido que el nuevo mensaje lo atienda "
        f"{tienda.NOMBRES[destino]}. No lo contestes: traspasa el caso a {destino} con "
        f"la herramienta transferir y termina.",
        [herramienta_transferir(buzon, "nota", departamento)])
    yield from agente.trabajar(
        f"{encargo}\n\nEste nuevo mensaje no lo contestas tú: lo atenderá "
        f"{tienda.NOMBRES[destino]}. Tu única tarea ahora es traspasarle el caso con la "
        f"herramienta transferir, con una nota que le sirva para contestarlo.", traza)
    return buzon.get("nota", "(sin nota)")


def traspasos(caso, traza, que="conversacion", recordar=""):
    """Traspasos: el primer mensaje lo contesta el departamento al que escribe el
    cliente. El segundo le llega a ese mismo agente, que puede contestarlo o
    traspasar el caso con la herramienta transferir. «que» es lo que se lleva el
    que lo recibe: solo el mensaje, toda la conversación o la nota de traspaso."""
    historia, notas = [], {"inutiles": 0, "quien": []}
    primero = caso["turnos"][0]
    departamento = primero["departamento"]
    texto = yield from atender(especialista(departamento),
                               con_historia([], primero["mensaje"]), traza, notas)
    notas["quien"].append(departamento)
    historia += [("Cliente", primero["mensaje"]), (tienda.NOMBRES[departamento], texto)]
    mensaje = caso["turnos"][1]["mensaje"]
    encargo = con_historia(historia, mensaje) + recordar
    esperado = caso["turnos"][1]["departamento"]
    for _ in range(3):                      # como mucho, dos traspasos seguidos
        buzon = {}
        agente = especialista(departamento, ambito(departamento) + TRASPASO,
                              [herramienta_transferir(buzon, que, departamento)])
        texto = yield from atender(agente, encargo, traza, buzon)
        notas["repreguntas"] = notas.get("repreguntas", 0) + buzon.get("repreguntas", 0)
        if "transferido" not in buzon:
            break
        notas["inutiles"] += buzon["transferido"] != esperado   # traspaso equivocado
        departamento = buzon["transferido"]
        if que == "mensaje":
            encargo = f"Mensaje del cliente: «{mensaje}»"
        elif que == "conversacion":
            encargo = con_historia(historia, mensaje)
        else:
            encargo = (f"Nota de traspaso de tu compañero:\n{buzon['nota']}\n\n"
                       f"Mensaje del cliente: «{mensaje}»")
    notas["quien"].append(departamento)
    return texto, notas


TRASPASO = (" Si el nuevo mensaje del cliente es de otro departamento, no lo contestes, "
            "aunque creas saber la respuesta: traspasa el caso con la herramienta "
            "transferir y termina.")


def herramienta_transferir(buzon, que, desde):
    """La herramienta de traspaso. Con la nota, pide los campos de una nota de
    traspaso: quién es el cliente, qué se ha comprobado y qué queda por hacer."""
    if que != "nota":
        @equipo.herramienta("Traspasa el caso a otro departamento.",
                            departamento=f"Uno de: {', '.join(RUEDA)}")
        def transferir(departamento):
            buzon["transferido"] = departamento if departamento in RUEDA else desde
            return {"transferido": True}
        return transferir

    @equipo.herramienta(
        "Traspasa el caso a otro departamento con una nota de traspaso. Quien lo "
        "recibe no ve la conversación: solo tu nota y el último mensaje del cliente.",
        departamento=f"Uno de: {', '.join(RUEDA)}",
        cliente="Quién es el cliente: nombre o empresa, y sus números de pedido",
        datos_comprobados="Todo lo que has consultado y puede servir, con sus valores "
                          "(fechas, productos, tallas, ciudad, importes)",
        pendiente="Lo que pide el cliente y queda por resolver")
    def transferir(departamento, cliente, datos_comprobados, pendiente):
        buzon["transferido"] = departamento if departamento in RUEDA else desde
        buzon["nota"] = (f"Cliente: {cliente}\nDatos comprobados: {datos_comprobados}"
                         f"\nPendiente: {pendiente}")
        return {"transferido": True}
    return transferir


FORMAS = {"un solo mensaje": un_mensaje,
          "turnos fijos": rueda,
          "moderador": moderador,
          "moderador con el mensaje": lambda c, t: moderador(c, t, "mensaje"),
          "moderador con nota": lambda c, t: moderador(c, t, "nota"),
          "moderador con los datos": lambda c, t: moderador(c, t, "datos"),
          "traspaso con el mensaje": lambda c, t: traspasos(c, t, "mensaje"),
          "traspaso con la conversación": lambda c, t: traspasos(c, t, "conversacion"),
          "traspaso con nota": lambda c, t: traspasos(c, t, "nota")}


# --- El experimento --------------------------------------------------------------------

def probar(modelo, forma, casos, semilla, formas=FORMAS):
    trazas = [[] for _ in casos]
    finales = equipo.ejecutar(modelo, [formas[forma](c, t) for c, t in zip(casos, trazas)],
                              temperatura=TEMPERATURA, semilla=semilla)
    filas = []
    for c, (texto, notas), traza in zip(casos, finales, trazas):
        filas.append({"id": c["id"], "esperada": c["respuesta"], "respuesta": texto,
                      "acierta": tienda.acierta(texto, c["respuesta"]),
                      "departamento_bien": notas["quien"][-1] == c["turnos"][1]["departamento"],
                      "inutiles": notas["inutiles"],
                      "repreguntas": notas.get("repreguntas", 0), "quien": notas["quien"],
                      **equipo.gasto(traza), "traza": traza})
    print(f"  {forma} (semilla {semilla}): {sum(f['acierta'] for f in filas)}/{len(filas)}",
          flush=True)
    return filas


def resumen(filas):
    return {"casos": len(filas), "aciertos": sum(f["acierta"] for f in filas),
            "departamento_bien": sum(f["departamento_bien"] for f in filas),
            "inutiles": sum(f["inutiles"] for f in filas),
            "repreguntas": sum(f["repreguntas"] for f in filas),
            "llamadas": round(sum(f["llamadas"] for f in filas) / len(filas), 2),
            "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in filas)}


def main(archivo="resultados.json", *formas):
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    casos = tienda.consultas("conversaciones.json")
    for semilla in (1, 2, 3):
        for forma in formas or FORMAS:
            clave = f"{forma} · semilla {semilla}"
            if clave in resultados:   # ya hecho en otra ejecución
                continue
            filas = probar(modelo, forma, casos, semilla)
            resultados[clave] = {"resumen": resumen(filas), "filas": filas}
            Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False,
                                                indent=1), encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos["resumen"]
        print(f"{clave:42s} {r['aciertos']}/{r['casos']}  departamento "
              f"{r['departamento_bien']}  inútiles {r['inutiles']}  repreguntas "
              f"{r['repreguntas']}  llamadas {r['llamadas']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
