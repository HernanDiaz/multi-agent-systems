"""Los datos y las herramientas de los departamentos de Ciclos Norte.

Cada departamento tiene sus datos, su manual y sus herramientas: ventas (catálogo,
existencias, envíos y pagos), atención al cliente (clientes, pedidos, devoluciones,
cambios y garantía), taller (tarifas, historial de reparaciones y agenda), alquiler
(flota, rutas guiadas y ocupación) y empresas (flotas, renting y mantenimiento).
"""
import ast
import datetime
import json
import operator
import re
from pathlib import Path

from equipo import herramienta

DATOS = Path(__file__).resolve().parent.parent / "datos" / "tienda"
HOY = "2026-10-08"
DIA_HOY = "jueves 8 de octubre de 2026"


def _json(nombre):
    return json.loads((DATOS / nombre).read_text(encoding="utf-8"))


CATALOGO = {p["ref"]: p for p in _json("catalogo.json")}
EXISTENCIAS = _json("existencias.json")
CLIENTES = _json("clientes.json")
PEDIDOS = _json("pedidos.json")
TALLER = _json("taller.json")
ALQUILER = _json("alquiler.json")
EMPRESAS = _json("empresas.json")


def manual(departamento):
    """El manual de un departamento («ventas», «atencion», «taller») o, con
    «condiciones_generales», las condiciones de venta completas."""
    return (DATOS / "manuales" / f"{departamento}.md").read_text(encoding="utf-8")


def normalizar(texto):
    """Minúsculas y sin tildes, para buscar sin que importe cómo se escribe."""
    return str(texto).lower().translate(str.maketrans("áéíóúü", "aeiouu"))


# --- Ventas ------------------------------------------------------------------------

@herramienta("Busca productos del catálogo por nombre, referencia o categoría. "
             "Devuelve referencia, nombre, categoría y precio con IVA.",
             texto="Lo que se busca, por ejemplo «casco» o «Montaña 29»")
def buscar_producto(texto):
    palabras = normalizar(texto).split()
    encontrados = [{"ref": p["ref"], "nombre": p["nombre"],
                    "categoria": p["categoria"], "precio": p["precio"]}
                   for p in CATALOGO.values()
                   if all(w in normalizar(p["ref"] + " " + p["nombre"] + " "
                                       + p["categoria"]) for w in palabras)]
    return encontrados[:10] or {"aviso": "No hay productos que coincidan."}


@herramienta("Unidades en el almacén de un producto, por talla, y fecha de la "
             "próxima reposición si la hay.",
             ref="Referencia del producto, por ejemplo «MT-2910»")
def ver_existencias(ref):
    ref = ref.strip().upper()
    if ref not in CATALOGO:
        return {"error": f"No existe la referencia {ref}."}
    datos = EXISTENCIAS.get(ref)
    if datos is None:
        return {"ref": ref, "aviso": "Producto de pedido bajo encargo: sin "
                                     "existencias en el almacén."}
    return {"ref": ref, **datos}


# --- Atención al cliente ----------------------------------------------------------

@herramienta("Busca un cliente por su nombre o su código (CL-…). Devuelve sus datos "
             "y los números de sus pedidos en la web.",
             cliente="Nombre o código del cliente")
def buscar_cliente(cliente):
    clave = normalizar(cliente)
    for codigo, datos in CLIENTES.items():
        if clave in (normalizar(codigo), normalizar(datos["nombre"])) or \
                clave in normalizar(datos["nombre"]):
            pedidos = [n for n, p in PEDIDOS.items() if p["cliente"] == codigo]
            return {"codigo": codigo, **datos, "pedidos": pedidos}
    return {"error": f"No hay ningún cliente «{cliente}»."}


@herramienta("Todos los datos de un pedido de la web: líneas, envío, importe, "
             "estado, fechas, destino y pago.",
             numero="Número del pedido, por ejemplo «CN-10482»")
def ver_pedido(numero):
    numero = numero.strip().upper()
    if numero not in PEDIDOS:
        return {"error": f"No existe el pedido {numero}."}
    return {"numero": numero, **PEDIDOS[numero]}


# --- Taller ------------------------------------------------------------------------

@herramienta("La ficha de tarifas del taller: precio por hora, servicios, tiempo "
             "de cada trabajo y precio de las piezas.")
def tarifas_taller():
    return {clave: TALLER[clave] for clave in
            ("tarifa_hora", "servicios", "trabajos", "piezas")}


@herramienta("Historial del taller de un cliente: bicicletas, fechas, trabajos "
             "hechos e importes.",
             cliente="Nombre o código del cliente")
def historial_taller(cliente):
    datos = buscar_cliente(cliente)
    if "error" in datos:
        return datos
    filas = [h for h in TALLER["historial"] if h["cliente"] == datos["codigo"]]
    return {"cliente": datos["codigo"], "nombre": datos["nombre"],
            "historial": filas or "sin visitas al taller"}


@herramienta("Huecos libres en la agenda del taller un día concreto.",
             fecha="Fecha en formato AAAA-MM-DD")
def agenda_taller(fecha):
    dia = TALLER["agenda"].get(fecha.strip())
    if dia is None:
        return {"fecha": fecha, "aviso": "Ese día no está en la agenda abierta."}
    return {"fecha": fecha, **dia}


# --- Alquiler ---------------------------------------------------------------------

@herramienta("La ficha de alquiler: precios por hora, día y semana de cada modelo "
             "de la flota, unidades, y precio y plazas de las rutas guiadas.")
def tarifas_alquiler():
    return {"flota": ALQUILER["flota"], "rutas": ALQUILER["rutas"]}


@herramienta("Bicicletas de alquiler y plazas de rutas guiadas ya reservadas un día.",
             fecha="Fecha en formato AAAA-MM-DD")
def reservas_alquiler(fecha):
    return {"fecha": fecha, "reservadas": ALQUILER["ocupacion"].get(fecha.strip(), {})}


# --- Empresas ----------------------------------------------------------------------

@herramienta("Cuotas mensuales de renting por bicicleta, sin IVA, según el modelo y "
             "el plazo en meses.")
def cuotas_renting():
    return EMPRESAS["renting_cuota_mensual"]


@herramienta("Contrato de una empresa cliente: tipo, bicicletas, plazos y pagos.",
             empresa="Nombre de la empresa")
def ver_empresa(empresa):
    clave = normalizar(empresa)
    for nombre, datos in EMPRESAS["clientes_empresa"].items():
        if clave in normalizar(nombre) or normalizar(nombre) in clave:
            return {"empresa": nombre, **datos}
    return {"error": f"No hay ninguna empresa cliente «{empresa}»."}


# --- Común --------------------------------------------------------------------------

_OPERACIONES = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
                ast.Div: operator.truediv, ast.USub: operator.neg}


def _valor(nodo):
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPERACIONES:
        return _OPERACIONES[type(nodo.op)](_valor(nodo.left), _valor(nodo.right))
    if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in _OPERACIONES:
        return _OPERACIONES[type(nodo.op)](_valor(nodo.operand))
    raise ValueError("solo números, paréntesis y + - * /")


@herramienta("Calcula una operación aritmética con números, paréntesis y + - * /.",
             expresion="La operación, por ejemplo «75 + 2 * (0.25 * 30 + 18)»")
def calcular(expresion):
    try:
        resultado = _valor(ast.parse(str(expresion).replace(",", "."),
                                     mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError) as error:
        return {"error": f"No se puede calcular: {error}"}
    return {"resultado": round(resultado, 2)}


_DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


@herramienta("Suma (o resta, con un número negativo) días a una fecha y dice qué día "
             "de la semana cae.",
             fecha="Fecha en formato AAAA-MM-DD", dias="Días que se suman (número)")
def sumar_dias(fecha, dias):
    try:
        dia = datetime.date.fromisoformat(fecha.strip()) + datetime.timedelta(days=int(dias))
    except (ValueError, TypeError) as error:
        return {"error": f"Fecha o días no válidos: {error}"}
    return {"fecha": dia.isoformat(), "dia_semana": _DIAS[dia.weekday()]}


@herramienta("Días que hay entre dos fechas (negativo si la segunda es anterior).",
             desde="Fecha en formato AAAA-MM-DD", hasta="Fecha en formato AAAA-MM-DD")
def dias_entre(desde, hasta):
    try:
        dias = (datetime.date.fromisoformat(hasta.strip())
                - datetime.date.fromisoformat(desde.strip())).days
    except ValueError as error:
        return {"error": f"Fecha no válida: {error}"}
    return {"dias": dias}


COMUNES = [calcular, sumar_dias, dias_entre]
HERRAMIENTAS = {"ventas": [buscar_producto, ver_existencias],
                "atencion": [buscar_cliente, ver_pedido],
                "taller": [tarifas_taller, historial_taller, agenda_taller],
                "alquiler": [tarifas_alquiler, reservas_alquiler],
                "empresas": [cuotas_renting, ver_empresa]}
NOMBRES = {"ventas": "ventas", "atencion": "atención al cliente", "taller": "taller",
           "alquiler": "alquiler y rutas", "empresas": "empresas"}
TIENDA_PEQUENA = ["ventas", "atencion", "taller"]
TIENDA_COMPLETA = list(HERRAMIENTAS)


def herramientas_de(departamentos):
    """Las herramientas de varios departamentos juntos, más las comunes."""
    return [h for d in departamentos for h in HERRAMIENTAS[d]] + COMUNES


# --- Consultas con respuesta conocida ---------------------------------------------

def consultas(archivo="consultas.json"):
    ruta = DATOS.parent / "consultas" / archivo
    return json.loads(ruta.read_text(encoding="utf-8"))


def respuesta_final(texto):
    """Lo que hay tras la última «RESPUESTA:» del texto. Si no la hay, una respuesta
    muy corta («990», «retrasado») se toma entera; si no, None."""
    if not texto:
        return None
    if "RESPUESTA:" not in texto.upper():
        return texto.strip() if len(texto.strip()) <= 25 else None
    return texto[texto.upper().rfind("RESPUESTA:") + len("RESPUESTA:"):].strip()


def leer_numero(texto):
    """El primer número de un texto, escrito a la española (1.379,50) o no (1379.5)."""
    hallado = re.search(r"-?\d[\d.,]*", texto)
    if not hallado:
        return None
    cifra = hallado.group().rstrip(".,")
    if "," in cifra:                                 # 1.379,50 o 19,5
        cifra = cifra.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", cifra):  # 1.379
        cifra = cifra.replace(".", "")
    return float(cifra)


def acierta(texto, esperada):
    """True si la respuesta final coincide con la esperada: el mismo número (con
    un céntimo de margen), la misma fecha, el mismo sí o no, o la palabra pedida."""
    valor = respuesta_final(texto)
    if valor is None:
        return False
    valor = normalizar(valor).replace("€", " ").replace("euros", " ")
    if isinstance(esperada, (int, float)):
        numero = leer_numero(valor)
        return numero is not None and abs(numero - esperada) < 0.011
    esperada = normalizar(esperada)
    if esperada in ("si", "no"):
        return valor.strip(" .¡!*").startswith(esperada)
    return esperada in valor
