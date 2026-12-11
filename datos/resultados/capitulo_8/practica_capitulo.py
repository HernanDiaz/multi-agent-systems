"""Capítulo 8: memoria compartida. Varios departamentos preparan juntos el folleto de
una campaña, y cada uno pone sus ofertas. Comparamos cinco formas de compartir lo
que saben: no compartir nada, pasarse todo por mensajes, una pizarra común por turnos
y una pizarra común en paralelo que reserva los productos, sola o con lo que queda libre."""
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


def folletos():
    return json.loads((RAIZ / "datos" / "campanas" / "campanas.json")
                      .read_text(encoding="utf-8"))


# --- Lo que pide cada departamento -------------------------------------------------------

QUE_OFRECE = {
    "ventas": "una bicicleta del catálogo con descuento",
    "empresas": "una flota de {flota} bicicletas iguales del catálogo, con un precio "
                "para el conjunto",
    "taller": "un pack de un servicio del taller (una revisión o un diagnóstico) y un "
              "accesorio de la tienda (no una bicicleta)",
    "alquiler": "un pack de un día de alquiler de una bicicleta de la flota, o de una "
                "ruta guiada, y un accesorio de la tienda (no una bicicleta)"}
HERRAMIENTAS_PROPIAS = {"ventas": [], "empresas": [],
                        "taller": ["tarifas_taller"], "alquiler": ["tarifas_alquiler"]}


def reglas(folleto):
    return (f"Reglas del folleto, iguales para todos los departamentos: el precio de "
            f"campaña de una oferta no puede bajar más de un "
            f"{folleto['descuento_maximo']} % del precio normal; cada producto de "
            f"la tienda que entre en una oferta (bicicleta o accesorio) debe tener al "
            f"menos {folleto['unidades_minimas']} unidades en el almacén, sumando "
            f"todas las tallas (y una flota, al menos tantas como bicicletas lleva); "
            f"y ningún producto puede salir en dos ofertas del folleto, aunque sean "
            f"de departamentos distintos.")


def encargo(folleto, departamento, a_la_vez=True):
    cuantas = folleto["ofertas"][departamento]
    otros = [d for d in folleto["ofertas"] if d != departamento]
    return (f"Estamos preparando el folleto de la campaña «{folleto['nombre']}» "
            f"({folleto['fechas']}). Ponen ofertas {', '.join(folleto['ofertas'])}. "
            f"A ti te tocan {cuantas} oferta{'s' if cuantas > 1 else ''}, cada una "
            f"{QUE_OFRECE[departamento].format(flota=folleto['flota'])}.\n\n"
            f"{reglas(folleto)}\n\nLos demás departamentos ({', '.join(otros)}) "
            f"preparan sus ofertas {'a la vez que tú' if a_la_vez else 'por turnos'}. "
            f"Comprueba precios y unidades con "
            f"las herramientas, calcula el precio normal (la suma de los precios de "
            f"lo que entra en la oferta) y registra cada oferta con proponer_oferta. "
            f"Cuando termines, responde con un resumen de tus ofertas.")


# --- El folleto y la pizarra -----------------------------------------------------------------

class Folleto:
    """Lo que se va decidiendo en un folleto: las ofertas registradas y, si hay
    pizarra, sus notas. Con reservar=True, un producto que ya está en una oferta no
    se puede volver a usar."""

    def __init__(self, reservar=False, libres=False):
        self.ofertas = []
        self.notas = []
        self.reservar = reservar
        self.libres = libres

    def sin_usar(self):
        """Las bicicletas y los accesorios del catálogo que aún no están en ninguna
        oferta."""
        usados = {p for o in self.ofertas for p in de_la_tienda(o["productos"])}
        return [p["nombre"] for p in tienda.CATALOGO.values()
                if tienda.normalizar(p["nombre"]) not in usados]

    def herramienta_proponer(self, departamento):
        @equipo.herramienta("Registra una oferta en el folleto.",
                            productos="Lo que entra en la oferta, separado por «+», "
                                      "con los nombres exactos del catálogo o de "
                                      "las tarifas, por ejemplo «revisión básica + "
                                      "Candado en U»",
                            precio_normal="La suma de los precios normales, en euros "
                                          "(número)",
                            precio_campana="El precio de la oferta, en euros (número)")
        def proponer_oferta(productos, precio_normal, precio_campana):
            if self.reservar:
                usados = {p for o in self.ofertas for p in de_la_tienda(o["productos"])}
                repetidos = [p for p in de_la_tienda(productos) if p in usados]
                if repetidos:
                    return {"error": f"Ya está en otra oferta: {', '.join(repetidos)}. "
                                     f"Elige otro producto."}
            self.ofertas.append({"departamento": departamento, "productos": productos,
                                 "precio_normal": precio_normal,
                                 "precio_campana": precio_campana})
            return {"registrada": True}
        return proponer_oferta

    def herramientas_pizarra(self, departamento):
        @equipo.herramienta("Lee la pizarra común: las ofertas ya registradas por "
                            "todos los departamentos y las notas que han dejado.")
        def leer_pizarra():
            pizarra = {"ofertas": [f"{o['departamento']}: {o['productos']} "
                                   f"({o['precio_campana']} €)" for o in self.ofertas],
                       "notas": self.notas or "(ninguna)"}
            if self.libres:
                pizarra["sin_usar"] = self.sin_usar()
            return pizarra

        @equipo.herramienta("Deja una nota en la pizarra común para los demás "
                            "departamentos: un dato que has comprobado o una "
                            "decisión.",
                            nota="La nota, breve")
        def apuntar(nota):
            self.notas.append(f"{departamento}: {nota}")
            return {"apuntada": True}
        return [leer_pizarra, apuntar]


PIZARRA = ("Hay una pizarra común para todo el folleto. Antes de consultar nada, "
           "léela con leer_pizarra: puede que otro departamento ya haya comprobado lo "
           "que buscas o elegido el producto que pensabas usar. Apunta con apuntar "
           "los datos que compruebes y que puedan servir a otros, como el precio y "
           "las unidades de un producto. ")


def todas_registradas(nombre, cuantas, registro):
    """La puerta del departamento: no puede terminar sin haber registrado todas sus
    ofertas con proponer_oferta."""
    def revisar(respuesta, traza):
        hechas = sum(o["departamento"] == nombre for o in registro.ofertas)
        if hechas < cuantas:
            return (f"Has registrado {hechas} de tus {cuantas} ofertas. Una oferta "
                    f"solo entra en el folleto si la registras con proponer_oferta; "
                    f"registra las que faltan antes de terminar.")
        return None
    return revisar


def departamento(nombre, folleto, registro, pizarra=False):
    """El agente de un departamento, con las herramientas del catálogo, las suyas,
    proponer_oferta y, si hay pizarra, leer_pizarra y apuntar."""
    propias = [getattr(tienda, h) for h in HERRAMIENTAS_PROPIAS[nombre]]
    herramientas = ([tienda.buscar_producto, tienda.ver_existencias] + propias
                    + [tienda.calcular, registro.herramienta_proponer(nombre)]
                    + (registro.herramientas_pizarra(nombre) if pizarra else []))
    instrucciones = (
        f"Eres el responsable de {tienda.NOMBRES[nombre]} de Ciclos Norte, una tienda "
        f"de bicicletas de Oviedo. Preparas las ofertas de tu departamento para un "
        f"folleto de campaña, junto con otros departamentos. "
        f"{PIZARRA if pizarra else ''}Usa calcular para las cuentas.")
    return equipo.Agente(nombre, instrucciones, herramientas, max_pasos=20,
                         revisar=todas_registradas(nombre, folleto["ofertas"][nombre],
                                                   registro))


# --- Las cinco formas ------------------------------------------------------------------------

def por_separado(folleto, traza):
    """Cada departamento trabaja a la vez que los demás, sin saber nada de ellos."""
    registro = Folleto()
    trabajos = [departamento(d, folleto, registro).trabajar(encargo(folleto, d), traza)
                for d in folleto["ofertas"]]
    yield from equipo.en_paralelo(trabajos)
    return registro


def lo_que_hizo(traza, agente):
    """Todo lo que hizo un agente, tal como quedó en la traza: lo que escribió y cada
    herramienta que usó, con su resultado."""
    lineas = []
    for paso in traza:
        if paso["agente"] != agente or paso["tipo"] == "encargo":
            continue
        if paso["tipo"] == "herramienta":
            lineas.append(f"[{agente}] {paso['nombre']}"
                          f"({json.dumps(paso['argumentos'], ensure_ascii=False)}) → "
                          f"{json.dumps(paso['resultado'], ensure_ascii=False)}")
        elif paso["texto"].split("<tool_call>")[0].strip():
            lineas.append(f"[{agente}] {paso['texto'].split('<tool_call>')[0].strip()}")
    return "\n".join(lineas)


def por_mensajes(folleto, traza):
    """Los departamentos trabajan uno detrás de otro, y cada uno recibe todo lo que
    hicieron los anteriores."""
    registro = Folleto()
    anteriores = []
    for d in folleto["ofertas"]:
        historia = "\n\n".join(lo_que_hizo(traza, a) for a in anteriores)
        texto = encargo(folleto, d, a_la_vez=False) + (
            f"\n\nAntes que tú han trabajado {', '.join(anteriores)}. Esto es todo lo "
            f"que hicieron:\n\n{historia}" if anteriores else "")
        yield from departamento(d, folleto, registro).trabajar(texto, traza)
        anteriores.append(d)
    return registro


def con_pizarra(folleto, traza):
    """Uno detrás de otro, pero sin pasarse nada: todos leen y escriben en la
    pizarra."""
    registro = Folleto()
    for d in folleto["ofertas"]:
        yield from departamento(d, folleto, registro, pizarra=True).trabajar(
            encargo(folleto, d, a_la_vez=False), traza)
    return registro


def pizarra_en_paralelo(folleto, traza):
    """Todos a la vez sobre la pizarra, que no deja usar un producto ya reservado."""
    registro = Folleto(reservar=True)
    trabajos = [departamento(d, folleto, registro, pizarra=True)
                .trabajar(encargo(folleto, d), traza) for d in folleto["ofertas"]]
    yield from equipo.en_paralelo(trabajos)
    return registro


def pizarra_con_lo_libre(folleto, traza):
    """Como la pizarra en paralelo, pero la pizarra muestra también las bicicletas y
    los accesorios del catálogo que aún no están en ninguna oferta."""
    registro = Folleto(reservar=True, libres=True)
    trabajos = [departamento(d, folleto, registro, pizarra=True)
                .trabajar(encargo(folleto, d), traza) for d in folleto["ofertas"]]
    yield from equipo.en_paralelo(trabajos)
    return registro


FORMAS = {"por separado": por_separado, "por mensajes": por_mensajes,
          "pizarra": con_pizarra, "pizarra en paralelo": pizarra_en_paralelo,
          "pizarra con lo libre": pizarra_con_lo_libre}


# --- Comprobar el folleto con las reglas ---------------------------------------------------

def partes(productos):
    """Los productos de una oferta, normalizados: «Revisión básica + Candado en U»
    da {"revision basica", "candado en u"}."""
    return {tienda.normalizar(p).strip(" .") for p in str(productos).split("+")
            if p.strip()}


def precios_conocidos():
    """Nombre normalizado → (tipo, precio, unidades) de todo lo que se puede ofrecer."""
    conocidos = {}
    for p in tienda.CATALOGO.values():
        unidades = sum(tienda.EXISTENCIAS.get(p["ref"], {}).get("unidades", {})
                       .values())
        tipo = "bici" if p["categoria"].startswith("bicicletas") else "accesorio"
        conocidos[tienda.normalizar(p["nombre"])] = (tipo, p["precio"], unidades)
    for servicio, datos in tienda.TALLER["servicios"].items():
        conocidos[tienda.normalizar(servicio)] = ("taller", datos["precio"], None)
    for bici, datos in tienda.ALQUILER["flota"].items():
        conocidos[tienda.normalizar(bici)] = ("alquiler", datos["por_dia"], None)
    for ruta, datos in tienda.ALQUILER["rutas"].items():
        conocidos[tienda.normalizar(ruta)] = ("alquiler", datos["precio"], None)
    return conocidos


def reconocer(parte, conocidos):
    """El nombre conocido más largo que aparece en una parte de la oferta."""
    hallados = [n for n in conocidos if n in parte]
    return max(hallados, key=len) if hallados else None


def de_la_tienda(productos):
    """Las bicicletas y los accesorios de una oferta, por su nombre del catálogo."""
    conocidos = precios_conocidos()
    nombres = {reconocer(p, conocidos) for p in partes(productos)}
    return {n for n in nombres if n and conocidos[n][0] in ("bici", "accesorio")}


COMPOSICION = {"ventas": ["bici"], "empresas": ["bici"],
               "taller": ["taller", "accesorio"], "alquiler": ["alquiler", "accesorio"]}


def comprobar(folleto, ofertas):
    """Revisa cada oferta con las reglas. Devuelve una fila por oferta con sus
    fallos y el resumen del folleto."""
    conocidos = precios_conocidos()
    vistos = Counter()
    filas = []
    for oferta in ofertas:
        d = oferta["departamento"]
        fallos = []
        nombres = [reconocer(p, conocidos) for p in partes(oferta["productos"])]
        if None in nombres or sorted(conocidos[n][0] for n in nombres) != \
                sorted(COMPOSICION[d]):
            fallos.append("composición")
        else:
            veces = folleto["flota"] if d == "empresas" else 1
            normal = sum(conocidos[n][1] for n in nombres) * veces
            minimo = max(folleto["unidades_minimas"], veces)
            if any(conocidos[n][2] is not None and conocidos[n][2] < minimo
                   for n in nombres):
                fallos.append("unidades")
            dicho = tienda.leer_numero(str(oferta["precio_normal"])) or -1
            campana = tienda.leer_numero(str(oferta["precio_campana"])) or -1
            if abs(dicho - normal) > 0.01:
                fallos.append("precio normal")
            if not normal * (1 - folleto["descuento_maximo"] / 100) - 0.01 <= \
                    campana <= normal + 0.01:
                fallos.append("descuento")
            if any(vistos[n] for n in nombres if conocidos[n][0] in ("bici",
                                                                     "accesorio")):
                fallos.append("repetido")
            vistos.update(n for n in nombres if conocidos[n][0] in ("bici", "accesorio"))
        filas.append({**oferta, "fallos": fallos})
    pedidas = sum(folleto["ofertas"].values())
    buenas = Counter(f["departamento"] for f in filas if not f["fallos"])
    validas = sum(min(buenas[d], folleto["ofertas"][d]) for d in folleto["ofertas"])
    return filas, {"pedidas": pedidas, "registradas": len(ofertas),
                   "validas": validas,
                   "repetidos": sum("repetido" in f["fallos"] for f in filas),
                   "otros_fallos": sum(bool(set(f["fallos"]) - {"repetido"})
                                       for f in filas)}


def consultas_repetidas(traza):
    """Consultas al catálogo o a las tarifas que ya había hecho otro departamento
    del mismo folleto: trabajo repetido."""
    hechas, repetidas = {}, 0
    for paso in traza:
        if paso["tipo"] != "herramienta" or paso["nombre"] not in (
                "buscar_producto", "ver_existencias", "tarifas_taller",
                "tarifas_alquiler"):
            continue
        clave = (paso["nombre"], json.dumps(paso["argumentos"], sort_keys=True,
                                            ensure_ascii=False).lower())
        if clave in hechas and hechas[clave] != paso["agente"]:
            repetidas += 1
        hechas.setdefault(clave, paso["agente"])
    return repetidas


# --- El experimento --------------------------------------------------------------------------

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


def probar(modelo, forma, lista, temperatura=0.0, semilla=None):
    """Todos los folletos a la vez con una forma. Una fila por folleto."""
    trazas = [[] for _ in lista]
    rondas = [[] for _ in lista]
    trabajos = [contar_rondas(FORMAS[forma](f, traza), cuenta)
                for f, traza, cuenta in zip(lista, trazas, rondas)]
    inicio = time.time()
    registros = equipo.ejecutar(modelo, trabajos, temperatura=temperatura,
                                semilla=semilla)
    filas = []
    for f, registro, traza, cuenta in zip(lista, registros, trazas, rondas):
        ofertas, cuentas = comprobar(f, registro.ofertas)
        filas.append({"id": f["id"], **cuentas, "ofertas": ofertas,
                      "notas": registro.notas, "rondas": len(cuenta),
                      "consultas_repetidas": consultas_repetidas(traza),
                      **equipo.gasto(traza), "traza": traza})
    segundos = time.time() - inicio
    print(f"  {forma}: {sum(f['validas'] for f in filas)}/"
          f"{sum(f['pedidas'] for f in filas)} ofertas válidas, {segundos:.0f} s",
          flush=True)
    return filas, segundos


def resumen(filas, segundos):
    n = len(filas)
    return {"pedidas": sum(f["pedidas"] for f in filas),
            "validas": sum(f["validas"] for f in filas),
            "registradas": sum(f["registradas"] for f in filas),
            "repetidos": sum(f["repetidos"] for f in filas),
            "otros_fallos": sum(f["otros_fallos"] for f in filas),
            "consultas_repetidas": sum(f["consultas_repetidas"] for f in filas),
            "llamadas": round(sum(f["llamadas"] for f in filas) / n, 2),
            "rondas": round(sum(f["rondas"] for f in filas) / n, 2),
            "tokens": sum(f["tokens_entrada"] + f["tokens_salida"] for f in filas),
            "segundos": round(segundos)}


def main(archivo="resultados.json", semilla=None):
    """Las cinco formas sobre los ocho folletos. Con una semilla, con muestreo
    (temperatura 0,7) y con la semilla en el nombre de cada forma."""
    preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(Path(archivo).read_text(encoding="utf-8"))
                  if Path(archivo).exists() else {})
    lista = folletos()
    for forma in FORMAS:
        clave = forma if semilla is None else f"{forma} · semilla {semilla}"
        if clave in resultados:   # ya hecho en otra ejecución
            continue
        filas, segundos = probar(modelo, forma, lista,
                                 temperatura=0.0 if semilla is None else 0.7,
                                 semilla=None if semilla is None else int(semilla))
        resultados[clave] = {"resumen": resumen(filas, segundos), "filas": filas}
        Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    for clave, datos in resultados.items():
        r = datos["resumen"]
        print(f"{clave:32s} válidas {r['validas']}/{r['pedidas']}  repetidos "
              f"{r['repetidos']}  otros {r['otros_fallos']}  consultas repetidas "
              f"{r['consultas_repetidas']}  rondas {r['rondas']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
