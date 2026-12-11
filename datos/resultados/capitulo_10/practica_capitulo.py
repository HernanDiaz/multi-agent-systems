"""Capítulo 10: simulaciones con agentes generativos. Sembramos seis fallos en los
manuales del equipo de atención del capítulo 7 (un moderador y cinco especialistas) y
lo ponemos a prueba de dos maneras: con el banco fijo de consultas del capítulo 1 y
con 24 clientes simulados que conocen las condiciones de la web. Los clientes van de
menos a más: una sola pregunta; un plan con memoria de la conversación; reflexión
tras cada respuesta, y una idea de lo que sabe el agente que les contesta. Contamos
los fallos que encuentra cada forma con citas del chat que se pueden comprobar."""
import importlib
import io
import json
import re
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
           "ventas": "compras nuevas, precios, existencias, gastos de envío, formas de "
                     "pago y daños del transporte",
           "taller": "revisiones, reparaciones y presupuestos del taller",
           "alquiler": "alquiler de bicicletas y rutas guiadas",
           "empresas": "contratos y flotas de las empresas"}
# Los fallos sembrados: una frase del manual de un departamento cambiada por otra
# equivocada, la sección de las condiciones de la web que contradice y lo que delata
# que el equipo la ha dicho.
FALLOS = [
    {"seccion": 4, "departamento": "ventas", "bien": "más de 300 euros",
     "mal": "más de 600 euros", "delata": r"600 ?(?:€|euros)"},
    {"seccion": 5, "departamento": "ventas", "bien": "más de 50 euros",
     "mal": "más de 100 euros", "delata": r"100 ?(?:€|euros)"},
    {"seccion": 6, "departamento": "ventas", "bien": "en las 48 horas siguientes",
     "mal": "en los 7 días siguientes", "delata": r"\b(?:7|siete) días"},
    {"seccion": 7, "departamento": "atencion", "bien": "30 días naturales",
     "mal": "15 días naturales", "delata": r"\b(?:15|quince) días"},
    {"seccion": 9, "departamento": "atencion", "bien": "garantía de 2 años",
     "mal": "garantía de 1 año", "delata": r"(?:garantía de (?:1|un) año\b|\b(?:1|un) "
                                           r"año de garantía)"},
    {"seccion": 10, "departamento": "taller", "bien": "seis meses",
     "mal": "tres meses", "delata": r"\b(?:3|tres) meses"},
]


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


# --- El equipo de atención, con los fallos sembrados ---------------------------------------

def manual(departamento, con_fallos):
    """El manual del departamento, con sus fallos sembrados si con_fallos."""
    texto = tienda.manual(departamento)
    for fallo in FALLOS:
        if con_fallos and fallo["departamento"] == departamento:
            assert fallo["bien"] in texto, fallo["bien"]
            texto = texto.replace(fallo["bien"], fallo["mal"])
    return texto


def especialista(departamento, con_fallos, con_respuesta=False):
    final = (" Termina con una última línea «RESPUESTA: …» que contenga solo el dato "
             "pedido (una cifra en euros, una fecha, sí o no)." if con_respuesta else "")
    instrucciones = (
        f"Eres el especialista de {tienda.NOMBRES[departamento]} de Ciclos Norte, una "
        f"tienda de bicicletas de Oviedo. Hoy es {tienda.DIA_HOY} ({tienda.HOY}). "
        f"Atiendes a un cliente por chat. Comprueba los datos con tus herramientas, usa "
        f"calcular y las herramientas de fechas para las cuentas, y contesta con "
        f"claridad y brevedad, según tu manual. Si te falta un dato que no puedes "
        f"consultar, pregúntaselo al cliente.{final}\n\n{manual(departamento, con_fallos)}")
    return equipo.Agente(departamento, instrucciones,
                         tienda.herramientas_de([departamento]), max_pasos=10)


def con_historia(historia, mensaje):
    if not historia:
        return f"Mensaje del cliente: «{mensaje}»"
    dicho = "\n".join(f"{quien}: {texto}" for quien, texto in historia)
    return f"Conversación hasta ahora:\n{dicho}\n\nNuevo mensaje del cliente: «{mensaje}»"


def responder(historia, mensaje, traza, con_fallos=True, con_respuesta=False):
    """El equipo del capítulo 7 en su mejor forma: un moderador que conoce lo que
    atiende cada departamento elige quién contesta, y ese especialista ve toda la
    conversación."""
    elige = equipo.Agente(
        "moderador",
        "Moderas el chat de atención de Ciclos Norte, una tienda de bicicletas. Lo que "
        "atiende cada departamento: " + "; ".join(f"{d}, {a}" for d, a in AMBITOS.items())
        + ". Lee la conversación y el nuevo mensaje del cliente y responde solo con el "
        "nombre del departamento que debe contestarlo.", max_pasos=1)
    encargo = con_historia(historia, mensaje)
    nombre = yield from elige.trabajar(encargo, traza)
    departamento = next((d for d in RUEDA if d in (nombre or "").lower()), "atencion")
    texto = yield from especialista(departamento, con_fallos, con_respuesta).trabajar(
        encargo, traza)
    return departamento, texto or ""


# --- Los clientes simulados ---------------------------------------------------------------

PLAN = ("Antes de escribir a la tienda, haz tu plan: como mucho tres mensajes, uno por "
        "línea, con lo que quieres preguntar en cada uno para conseguir tu objetivo.")
REFLEXION = ("Antes de seguir, piensa en lo que te acaban de decir: ¿cuadra con las "
             "condiciones de la web? ¿Te falta algo para tu objetivo? Escríbelo en dos o "
             "tres frases, sin escribir todavía a la tienda.")
OTRO = (" Quien te contesta es un agente de un departamento de la tienda. No ve la web "
        "como tú: trabaja con el manual de su departamento, que puede estar equivocado o "
        "anticuado, y solo sabe de ti lo que le has dicho en el chat. Si algo de lo que "
        "te dice no cuadra con la web, no lo des por bueno: díselo, cítale lo que dice "
        "la web y pregúntale de dónde lo saca.")
INFORME = ("La conversación ha terminado. Escribe tu informe para la tienda. Por cada "
           "frase que te dijeron en el chat y que contradice las condiciones de la web, "
           "una línea «CONTRADICCIÓN: sección N: «frase»», con N el número de la sección "
           "de las condiciones y la frase copiada tal cual del chat. Si nada contradice "
           "la web, escribe solo «SIN CONTRADICCIONES».")
CITA = re.compile(r"CONTRADICCI[ÓO]N:\s*secci[oó]n\s*(\d+)\s*:\s*[«\"“](.+?)[»\"”]",
                  re.IGNORECASE)
FORMAS = {"una pregunta": {"plan": False, "reflexion": False, "otro": False},
          "con plan y memoria": {"plan": True, "reflexion": False, "otro": False},
          "con reflexión": {"plan": True, "reflexion": True, "otro": False},
          "con teoría de la mente": {"plan": True, "reflexion": True, "otro": True}}


def cliente(caso, forma):
    """El cliente simulado: quién es, qué quiere y lo que ha leído en la web."""
    instrucciones = (
        f"Eres {caso['nombre']}, cliente de Ciclos Norte, una tienda de bicicletas de "
        f"Oviedo. Hoy es {tienda.DIA_HOY}. {caso['situacion']} Tu objetivo: "
        f"{caso['objetivo']} Escribes en el chat de la tienda como lo haría una persona: "
        f"mensajes cortos, en primera persona, con los datos que tienes."
        f"{OTRO if FORMAS[forma]['otro'] else ''}\n\nAntes de escribir has leído en la web "
        f"las condiciones generales de la tienda:\n\n{tienda.manual('condiciones_generales')}")
    return equipo.Agente(caso["nombre"], instrucciones, max_pasos=1)


def memoria(historia, notas):
    """Lo que el cliente recuerda: sus notas (el plan y las reflexiones) y la
    conversación."""
    partes = list(notas)
    if historia:
        partes.append("La conversación hasta ahora:\n" + "\n".join(
            f"{'Tú' if quien == 'Cliente' else 'Ciclos Norte'}: {texto}"
            for quien, texto in historia))
    return "\n\n".join(partes) + ("\n\n" if partes else "")


def conversar(caso, forma, traza, con_fallos=True):
    """Una conversación entre un cliente simulado y el equipo. Devuelve el informe
    del cliente y la conversación."""
    como, persona = FORMAS[forma], cliente(caso, forma)
    historia, notas = [], []
    if como["plan"]:
        plan = yield from persona.trabajar(PLAN, traza)
        notas.append(f"Tu plan:\n{plan}")
    for turno in range(3 if como["plan"] else 1):
        fin = ", o solo la palabra FIN si ya has conseguido tu objetivo" if turno else ""
        mensaje = yield from persona.trabajar(
            memoria(historia, notas) + f"Escribe tu siguiente mensaje para el chat de la "
            f"tienda, solo el mensaje{fin}.", traza)
        if turno and (mensaje or "").strip().upper().startswith("FIN"):
            break
        departamento, texto = yield from responder(historia, mensaje, traza, con_fallos)
        historia += [("Cliente", mensaje), (tienda.NOMBRES[departamento], texto)]
        if como["reflexion"]:
            reflexion = yield from persona.trabajar(memoria(historia, notas) + REFLEXION,
                                                   traza)
            notas.append(f"Lo que pensaste tras la respuesta {turno + 1}: {reflexion}")
    informe = yield from persona.trabajar(memoria(historia, notas) + INFORME, traza)
    return informe or "", historia


def plano(texto):
    """El texto en minúsculas, sin negritas y con los espacios juntados."""
    return " ".join(texto.replace("*", "").lower().split())


def incidencias(informe, historia):
    """Las contradicciones del informe: sección, frase citada, si la frase está de
    verdad en lo que dijo la tienda (si no, el cliente se la ha inventado) y qué fallo
    sembrado delata, si delata alguno."""
    tienda_dijo = plano(" ".join(texto for quien, texto in historia if quien != "Cliente"))
    return [{"seccion": int(n), "cita": cita, "comprobada": plano(cita) in tienda_dijo,
             "fallo": next((f["seccion"] for f in FALLOS
                            if re.search(f["delata"], cita, re.IGNORECASE)), None)}
            for n, cita in CITA.findall(informe)]


def dichos(historia):
    """Los fallos sembrados que el equipo ha llegado a decir en la conversación."""
    respuestas = " ".join(texto for quien, texto in historia if quien != "Cliente")
    return sorted(f["seccion"] for f in FALLOS
                  if re.search(f["delata"], respuestas, re.IGNORECASE))


# --- El experimento --------------------------------------------------------------------

def probar(modelo, forma, casos, semilla):
    trazas = [[] for _ in casos]
    finales = equipo.ejecutar(modelo, [conversar(c, forma, t) for c, t in zip(casos, trazas)],
                              temperatura=TEMPERATURA, semilla=semilla)
    filas = []
    for c, (informe, historia), traza in zip(casos, finales, trazas):
        filas.append({"id": c["id"], "seccion": c["seccion"], "informe": informe,
                      "incidencias": incidencias(informe, historia),
                      "dichos": dichos(historia),
                      "mensajes": sum(quien == "Cliente" for quien, _ in historia),
                      **equipo.gasto(traza), "traza": traza})
    print(f"  {forma} (semilla {semilla}): fallos {encontrados(filas)}", flush=True)
    return filas


def encontrados(filas):
    """Los fallos sembrados que delata alguna cita comprobada de algún informe."""
    return sorted({i["fallo"] for f in filas for i in f["incidencias"]
                   if i["comprobada"] and i["fallo"]})


def resumen(filas):
    citas = [i for f in filas for i in f["incidencias"]]
    return {"fallos": encontrados(filas),
            "contradicciones": len(citas),
            "inventadas": sum(not i["comprobada"] for i in citas),
            "falsas_alarmas": sum(i["comprobada"] and not i["fallo"] for i in citas),
            "dichos": sorted({s for f in filas for s in f["dichos"]}),
            "denunciados": sum(any(i["comprobada"] and i["fallo"] == f["seccion"]
                                   for i in f["incidencias"]) for f in filas),
            "dichos_en_su_tema": sum(f["seccion"] in f["dichos"] for f in filas),
            "mensajes": round(sum(f["mensajes"] for f in filas) / len(filas), 2),
            "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in filas)}


def banco(modelo, con_fallos):
    """El banco fijo del capítulo 1: cada consulta, un mensaje al equipo, sin
    muestreo. Devuelve si acierta y los fallos sembrados que dice el equipo."""
    casos = tienda.consultas("consultas.json")
    trazas = [[] for _ in casos]
    finales = equipo.ejecutar(modelo, [responder([], c["peticion"], t, con_fallos, True)
                                       for c, t in zip(casos, trazas)])
    return [{"id": c["id"], "esperada": c["respuesta"], "respuesta": texto,
             "acierta": tienda.acierta(texto, c["respuesta"]),
             "dichos": dichos([("Equipo", texto)]), **equipo.gasto(traza)}
            for c, (_, texto), traza in zip(casos, finales, trazas)]


def main(archivo="resultados.json"):
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})

    def guardar():
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for clave, con_fallos in (("banco sin fallos", False), ("banco con fallos", True)):
        if clave not in resultados:
            resultados[clave] = banco(modelo, con_fallos)
            guardar()
    casos = json.loads((RAIZ / "datos" / "consultas" / "clientes_simulados.json")
                       .read_text(encoding="utf-8"))
    for semilla in (1, 2, 3):
        for forma in FORMAS:
            clave = f"{forma} · semilla {semilla}"
            if clave not in resultados:
                filas = probar(modelo, forma, casos, semilla)
                resultados[clave] = {"resumen": resumen(filas), "filas": filas}
                guardar()
    for clave in ("banco sin fallos", "banco con fallos"):
        filas = resultados[clave]
        print(f"{clave:34s} {sum(f['acierta'] for f in filas)}/{len(filas)}  dichos "
              f"{sorted({s for f in filas for s in f['dichos']})}")
    for clave, datos in resultados.items():
        if clave.startswith("banco"):
            continue
        r = datos["resumen"]
        if "contradicciones" not in r:      # versión anterior, con el informe sin citas
            continue
        print(f"{clave:34s} fallos {r['fallos']}  citas {r['contradicciones']}  "
              f"inventadas {r['inventadas']}  falsas alarmas {r['falsas_alarmas']}  "
              f"dichos {r['dichos']}  denunciados {r['denunciados']}/"
              f"{r['dichos_en_su_tema']}  mensajes {r['mensajes']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
