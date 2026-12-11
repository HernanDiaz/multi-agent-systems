"""Capítulo 6: enjambres en paralelo. Doscientas reseñas de clientes y un informe para
la dirección: cuántas quejas hay de cada tema y qué productos acumulan más. Un agente
que lo lee todo de golpe, uno que lo lee por trozos, uno detrás de otro, y un enjambre
de agentes que leen los trozos a la vez."""
import importlib
import io
import json
import re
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
TEMAS = ["entrega", "montaje", "taller", "atencion", "precio"]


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


def resenas():
    return json.loads((RAIZ / "datos" / "resenas" / "resenas.json")
                      .read_text(encoding="utf-8"))


TEMAS_EXPLICADOS = (
    "Los temas de queja son: entrega (el envío: retrasos, paquetes dañados, "
    "seguimiento), montaje (el producto llegó mal montado o mal ajustado), taller "
    "(revisiones y reparaciones en el taller de la tienda), atencion (el trato, las "
    "respuestas, las facturas, las devoluciones) y precio. Si la reseña no se queja "
    "de nada, el tema es ninguna. Un elogio no es una queja: cuenta solo de qué se "
    "queja el cliente.")


def lector():
    """El agente que lee un trozo de reseñas y etiqueta cada una."""
    return equipo.Agente(
        "lector",
        "Lees reseñas de clientes de Ciclos Norte, una tienda de bicicletas. "
        f"{TEMAS_EXPLICADOS} Para cada reseña escribe una línea con el formato "
        "«id | producto | tema», con el nombre del producto tal como aparece en la "
        "reseña. No escribas nada más.", max_pasos=1)


def como_texto(trozo):
    return "\n".join(f"{r['id']}: {r['texto']}" for r in trozo)


def leer_etiquetas(texto):
    """Las líneas «id | producto | tema» de una respuesta, como diccionario."""
    etiquetas = {}
    for linea in (texto or "").splitlines():
        partes = [p.strip(" *-") for p in linea.split("|")]
        if len(partes) == 3 and re.fullmatch(r"R\d{3}", partes[0]):
            tema = partes[2].lower().replace("ó", "o")
            etiquetas[partes[0]] = {"producto": partes[1], "queja": tema}
    return etiquetas


def informe(etiquetas):
    """El paso de reducir, en código: contar quejas por tema y por producto."""
    quejas = [e for e in etiquetas.values() if e["queja"] in TEMAS]
    por_tema = Counter(e["queja"] for e in quejas)
    por_producto = Counter(e["producto"] for e in quejas)
    return {"quejas": {t: por_tema[t] for t in TEMAS},
            "productos": [p for p, _ in por_producto.most_common(3)]}


# --- Las formas de hacer el informe -----------------------------------------------------

def trozos(lista, tamano):
    return [lista[i:i + tamano] for i in range(0, len(lista), tamano)]


def de_golpe(todas, traza):
    """Un agente lee las doscientas reseñas y escribe el informe."""
    agente = equipo.Agente(
        "analista",
        "Lees reseñas de clientes de Ciclos Norte, una tienda de bicicletas, y "
        f"preparas un informe para la dirección. {TEMAS_EXPLICADOS} Responde solo con "
        "un JSON con dos claves: «quejas», con el número de reseñas que se quejan de "
        "cada tema (entrega, montaje, taller, atencion, precio), y «productos», con "
        "los tres productos que acumulan más quejas, de más a menos.", max_pasos=1)
    texto = yield from agente.trabajar(como_texto(todas), traza)
    try:
        datos = json.loads(re.search(r"\{.*\}", texto, re.S).group())
        return {"quejas": {t: int(datos["quejas"].get(t, 0)) for t in TEMAS},
                "productos": list(datos["productos"])[:3]}, {}
    except (AttributeError, ValueError, KeyError, TypeError):
        return {"quejas": {t: 0 for t in TEMAS}, "productos": []}, {}


def uno_tras_otro(todas, traza, tamano=10):
    """Un agente lee los trozos de uno en uno: cada trozo espera al anterior."""
    etiquetas = {}
    for trozo in trozos(todas, tamano):
        texto = yield from lector().trabajar(como_texto(trozo), traza)
        etiquetas.update(leer_etiquetas(texto))
    return informe(etiquetas), etiquetas


def enjambre(todas, traza, tamano=10):
    """Un lector por trozo, todos a la vez (map); el programa junta y cuenta
    (reduce)."""
    textos = yield from equipo.en_paralelo(
        [lector().trabajar(como_texto(t), traza) for t in trozos(todas, tamano)])
    etiquetas = {}
    for texto in textos:
        etiquetas.update(leer_etiquetas(texto))
    return informe(etiquetas), etiquetas


def enjambre_reduce_agente(todas, traza, tamano=10):
    """El mismo enjambre, pero las cuentas finales las hace otro agente."""
    textos = yield from equipo.en_paralelo(
        [lector().trabajar(como_texto(t), traza) for t in trozos(todas, tamano)])
    etiquetas = {}
    for texto in textos:
        etiquetas.update(leer_etiquetas(texto))
    lineas = "\n".join(f"{i} | {e['producto']} | {e['queja']}"
                       for i, e in sorted(etiquetas.items()))
    agente = equipo.Agente(
        "redactor",
        "Recibes las reseñas de clientes ya etiquetadas, una por línea con el formato "
        "«id | producto | tema». Prepara el informe para la dirección. Responde solo "
        "con un JSON con dos claves: «quejas», con el número de reseñas de cada tema "
        "(entrega, montaje, taller, atencion, precio; las de tema ninguna no son "
        "quejas), y «productos», con los tres productos que acumulan más quejas, de "
        "más a menos.", max_pasos=1)
    texto = yield from agente.trabajar(lineas, traza)
    try:
        datos = json.loads(re.search(r"\{.*\}", texto, re.S).group())
        return {"quejas": {t: int(datos["quejas"].get(t, 0)) for t in TEMAS},
                "productos": list(datos["productos"])[:3]}, etiquetas
    except (AttributeError, ValueError, KeyError, TypeError):
        return {"quejas": {t: 0 for t in TEMAS}, "productos": []}, etiquetas


# --- La medida ----------------------------------------------------------------------------

def verdad(todas):
    return informe({r["id"]: r for r in todas})


def puntuar(hecho, etiquetas, todas):
    """Lo lejos que queda un informe del correcto, y los aciertos reseña a reseña."""
    correcto = verdad(todas)
    error = sum(abs(hecho["quejas"][t] - correcto["quejas"][t]) for t in TEMAS)
    productos = sum(p in correcto["productos"] for p in hecho["productos"])
    # Una reseña sin etiqueta cuenta como «ninguna»: los lectores suelen saltarse
    # las que no se quejan, y para el informe da igual.
    bien = sum(etiquetas.get(r["id"], {}).get("queja", "ninguna") == r["queja"]
               for r in todas)
    return {"error_cuentas": error, "productos_bien": productos,
            "etiquetas_bien": bien if etiquetas else None}


FORMAS = {"de golpe": de_golpe,
          "uno tras otro": uno_tras_otro,
          "enjambre": enjambre,
          "enjambre, reduce un agente": enjambre_reduce_agente,
          "enjambre, trozos de 1": lambda r, t: enjambre(r, t, 1),
          "enjambre, trozos de 50": lambda r, t: enjambre(r, t, 50)}


def probar(modelo, forma, todas, temperatura=0.0, semilla=None):
    traza = []
    modelo.reiniciar_cuenta()
    inicio = time.time()
    [(hecho, etiquetas)] = equipo.ejecutar(modelo, [FORMAS[forma](todas, traza)],
                                           temperatura=temperatura, semilla=semilla)
    fila = {"forma": forma, "segundos": round(time.time() - inicio, 1),
            "informe": hecho, **puntuar(hecho, etiquetas, todas), **equipo.gasto(traza),
            "etiquetas": etiquetas}
    print(f"  {forma}: error {fila['error_cuentas']}, productos "
          f"{fila['productos_bien']}/3, etiquetas {fila['etiquetas_bien']}, "
          f"{fila['segundos']} s, {fila['llamadas']} llamadas", flush=True)
    return fila


def main(archivo="resultados.json"):
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    todas = resenas()
    print("Informe correcto:", verdad(todas))
    pruebas = [(f, 0.0, None) for f in FORMAS]
    # Las dos formas que más importan, repetidas con muestreo.
    pruebas += [(f, 0.7, s) for f in ("de golpe", "enjambre") for s in (1, 2, 3)]
    for forma, temperatura, semilla in pruebas:
        clave = forma if semilla is None else f"{forma} · semilla {semilla}"
        if clave in resultados:   # ya hecho en otra ejecución
            continue
        resultados[clave] = probar(modelo, forma, todas, temperatura, semilla)
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for clave, f in resultados.items():
        print(f"{clave:34s} error {f['error_cuentas']:3d}  productos "
              f"{f['productos_bien']}/3  etiquetas {f['etiquetas_bien']}  "
              f"{f['segundos']:7.1f} s  llamadas {f['llamadas']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
