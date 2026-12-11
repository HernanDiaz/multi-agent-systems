"""Capítulo 5: debate y votación. Varias respuestas independientes a un mismo
presupuesto del taller, y tres formas de quedarse con una: votar, debatir o que
decida un juez."""
import importlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

RAIZ = Path.cwd()                           # donde están datos/ y comun_libro/
REPOSITORIO = ("https://github.com/HernanDiaz/multi-agent-systems/"
               "archive/refs/heads/main.zip")
equipo = tienda = None                      # los módulos comunes, tras preparar()
TEMPERATURA = 0.7                           # para que las respuestas sean distintas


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


FORMATO = ("Termina siempre tu respuesta con una última línea «RESPUESTA: …» que "
           "contenga solo el importe en euros (solo la cifra).")


PRESUPUESTAR = "Das presupuestos con tus herramientas y con tu manual."
JUZGAR = ("Eres el juez: recibes varias propuestas de presupuesto para un mismo cliente "
          "y decides cuál es la correcta, comprobando cada línea con el manual y las "
          "tarifas. Si ninguna lo es, calcula tú el presupuesto.")


DESGLOSE = ("Escribe el desglose: una línea por concepto, con la norma del manual "
            "que aplicas. ")


def taller(nombre="taller", papel=PRESUPUESTAR, desglose=DESGLOSE):
    """El especialista del taller: su manual y sus herramientas. «desglose» es lo
    que se le pide sobre cómo escribir el cálculo («» para no pedir nada). El papel
    dice qué hace: presupuestar o juzgar las propuestas de otros."""
    return equipo.Agente(
        nombre,
        f"Eres un especialista del taller de Ciclos Norte, una tienda de bicicletas de "
        f"Oviedo. Hoy es {tienda.DIA_HOY} ({tienda.HOY}). {papel} Comprueba los "
        f"datos con las herramientas y usa calcular y las herramientas de fechas para "
        f"las cuentas. {desglose}{FORMATO}\n\n"
        f"{tienda.manual('taller')}",
        tienda.herramientas_de(["taller"]), max_pasos=10)


def importe(texto):
    """El importe de la última línea RESPUESTA, o None."""
    return tienda.leer_numero(tienda.respuesta_final(texto or "") or "")


def mayoria(textos):
    """La respuesta más repetida (por importe). Con un empate, la primera."""
    importes = [importe(t) for t in textos]
    validos = [round(i, 2) for i in importes if i is not None]
    if not validos:
        return textos[0]
    ganador = Counter(validos).most_common(1)[0][0]
    return f"RESPUESTA: {ganador}"


# --- Las formas de decidir ------------------------------------------------------------

def una(mensaje, traza, desglose=DESGLOSE):
    """Una sola respuesta."""
    return (yield from taller(desglose=desglose).trabajar(mensaje, traza))


def votacion(mensaje, traza, n=5, desglose=DESGLOSE):
    """n respuestas independientes y gana la mayoría."""
    textos = yield from equipo.en_paralelo(
        [taller(f"taller {i + 1}", desglose=desglose).trabajar(mensaje, traza)
         for i in range(n)])
    return mayoria(textos)


def a_debate(mensaje, propia, otras):
    """El encargo de la segunda ronda de un debate."""
    ajenas = "\n\n".join(f"Respuesta de un compañero:\n{o}" for o in otras)
    return (f"Mensaje del cliente: «{mensaje}»\n\nTu respuesta anterior:\n{propia}\n\n"
            f"{ajenas}\n\nCompara los desgloses línea a línea con el manual y las "
            f"tarifas. Si un compañero tiene razón en algo, corrígete; si no, mantén "
            f"tu cálculo. Da tu presupuesto final.")


def debate(mensaje, traza, n=3, rondas=2, topologia="todos", desglose=DESGLOSE):
    """n agentes responden por separado y después, en cada ronda, leen las respuestas
    de otros y corrigen la suya. topologia: «todos» (cada uno lee a todos los demás)
    o «cadena» (cada uno lee solo al anterior). Al final se vota."""
    textos = yield from equipo.en_paralelo(
        [taller(f"taller {i + 1}", desglose=desglose).trabajar(mensaje, traza)
         for i in range(n)])
    for ronda in range(2, rondas + 1):
        if topologia == "todos":
            leen = [[j for j in range(n) if j != i] for i in range(n)]
        else:
            leen = [[(i - 1) % n] for i in range(n)]
        textos = yield from equipo.en_paralelo(
            [taller(f"taller {i + 1}, ronda {ronda}", desglose=desglose).trabajar(
                a_debate(mensaje, textos[i], [textos[j] for j in leen[i]]), traza)
             for i in range(n)])
    return mayoria(textos)


def juez(mensaje, traza, n=3, desglose=DESGLOSE):
    """n respuestas independientes y un juez, que las lee con el manual y las
    tarifas y da la respuesta final."""
    textos = yield from equipo.en_paralelo(
        [taller(f"taller {i + 1}", desglose=desglose).trabajar(mensaje, traza)
         for i in range(n)])
    propuestas = "\n\n".join(f"Propuesta {i + 1}:\n{t}" for i, t in enumerate(textos))
    return (yield from taller("juez", JUZGAR, desglose).trabajar(
        f"Mensaje del cliente: «{mensaje}»\n\n{propuestas}", traza))


FORMAS = {"una": una,
          "votación de 3": lambda m, t: votacion(m, t, 3),
          "votación de 5": votacion,
          "debate entre todos": debate,
          "debate en cadena": lambda m, t: debate(m, t, topologia="cadena"),
          "juez": juez}
# Las mismas formas con el especialista del capítulo 4, que no escribe el desglose.
SIN_DESGLOSE = {"una": lambda m, t: una(m, t, desglose=""),
                "votación de 3": lambda m, t: votacion(m, t, 3, desglose=""),
                "debate entre todos": lambda m, t: debate(m, t, desglose="")}


# --- El experimento --------------------------------------------------------------------

def probar(modelo, forma, casos, semilla, temperatura=TEMPERATURA, formas=None):
    formas = formas or FORMAS
    trazas = [[] for _ in casos]
    inicio = time.time()
    finales = equipo.ejecutar(modelo, [formas[forma](c["peticion"], t)
                                       for c, t in zip(casos, trazas)],
                              temperatura=temperatura, semilla=semilla)
    filas = []
    for c, final, traza in zip(casos, finales, trazas):
        primera_ronda = [t["texto"] for t in traza if t["tipo"] == "respuesta"
                    and t["agente"].startswith("taller") and "ronda" not in t["agente"]
                    and "<tool_call>" not in t["texto"]]
        filas.append({"id": c["id"], "esperada": c["respuesta"], "respuesta": final,
                      "acierta": tienda.acierta(final, c["respuesta"]),
                      "importes": [importe(t) for t in primera_ronda],
                      **equipo.gasto(traza)})
    print(f"  {forma} (semilla {semilla}, temperatura {temperatura}): "
          f"{sum(f['acierta'] for f in filas)}/{len(filas)}, "
          f"{time.time() - inicio:.0f} s", flush=True)
    return filas


def resumen(filas):
    return {"casos": len(filas), "aciertos": sum(f["acierta"] for f in filas),
            "llamadas": round(sum(f["llamadas"] for f in filas) / len(filas), 2),
            "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in filas)}


def main(archivo="resultados.json", *formas):
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    casos = tienda.consultas("presupuestos.json")
    for semilla in (1, 2, 3):
        for forma in formas or FORMAS:
            clave = f"{forma} · semilla {semilla}"
            if clave in resultados:   # ya hecho en otra ejecución
                continue
            filas = probar(modelo, forma, casos, semilla)
            resultados[clave] = {"resumen": resumen(filas), "filas": filas}
            Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False,
                                                indent=1), encoding="utf-8")
    # La base justa para una sola respuesta: sin muestreo, como en el capítulo 4.
    if "una · sin muestreo" not in resultados:
        filas = probar(modelo, "una", casos, None, temperatura=0.0)
        resultados["una · sin muestreo"] = {"resumen": resumen(filas), "filas": filas}
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    # Sin pedir el desglose: una respuesta sin muestreo y tres formas con semillas.
    pruebas = [("una", None, 0.0)] + [(f, s, TEMPERATURA) for s in (1, 2, 3)
                                      for f in SIN_DESGLOSE]
    for forma, semilla, temperatura in pruebas:
        clave = (f"{forma} · sin desglose · "
                 + ("sin muestreo" if semilla is None else f"semilla {semilla}"))
        if clave in resultados:
            continue
        filas = probar(modelo, forma, casos, semilla, temperatura, SIN_DESGLOSE)
        resultados[clave] = {"resumen": resumen(filas), "filas": filas}
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos["resumen"]
        print(f"{clave:44s} {r['aciertos']}/{r['casos']}  llamadas {r['llamadas']}  "
              f"tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
