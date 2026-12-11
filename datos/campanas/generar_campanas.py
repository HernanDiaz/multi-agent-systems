"""Genera campanas.json: ocho folletos de campaña de Ciclos Norte, cada uno con sus
reglas y con los departamentos que ponen ofertas.

Cada departamento pone un tipo de oferta. Ventas, una bicicleta con descuento.
Empresas, una flota de varias bicicletas iguales. El taller, un pack de un servicio
y un accesorio, y alquiler, un pack de un día de alquiler o una ruta y un accesorio. Las reglas son las mismas en todos los folletos,
con distintos números: el descuento máximo, las unidades mínimas en el almacén de
cada producto que entra en una oferta y que ningún producto salga en dos ofertas.

No hay una respuesta única: el programa del capítulo comprueba cada oferta con las
reglas. Este programa solo comprueba que cada folleto tiene solución, es decir, que
hay productos suficientes para que nadie repita.
Uso: python generar_campanas.py
"""
import json
from itertools import permutations
from pathlib import Path

AQUI = Path(__file__).parent
TIENDA = AQUI.parent / "tienda"

# (nombre, fechas, descuento máximo en %, unidades mínimas, bicicletas de una flota,
#  ofertas de cada departamento, en el orden en que trabajan)
FOLLETOS = [
    ("Primavera en bici", "del 15 al 28 de marzo", 15, 3, 5,
     {"ventas": 2, "taller": 2, "alquiler": 2}),
    ("Vuelta al cole", "del 1 al 14 de septiembre", 10, 3, 4,
     {"ventas": 2, "empresas": 1, "taller": 1, "alquiler": 1}),
    ("Semana de la movilidad", "del 16 al 22 de septiembre", 20, 4, 5,
     {"empresas": 2, "ventas": 1, "alquiler": 2}),
    ("Rebajas de verano", "del 1 al 15 de julio", 15, 4, 4,
     {"ventas": 2, "empresas": 1, "taller": 2}),
    ("Día de la bicicleta", "el 3 de junio", 10, 3, 5,
     {"taller": 2, "alquiler": 2, "ventas": 1}),
    ("Ruta de otoño", "del 1 al 31 de octubre", 15, 5, 5,
     {"alquiler": 2, "taller": 1, "empresas": 2}),
    ("Navidad sobre ruedas", "del 1 al 24 de diciembre", 20, 3, 4,
     {"ventas": 2, "empresas": 2, "taller": 1, "alquiler": 1}),
    ("Empresas en marcha", "del 1 al 31 de mayo", 15, 4, 5,
     {"empresas": 2, "ventas": 2, "taller": 1}),
]


def cargar(nombre):
    return json.loads((TIENDA / nombre).read_text(encoding="utf-8"))


def candidatos(minimo, flota):
    """Bicicletas y accesorios que pueden entrar en una oferta, según las unidades."""
    catalogo, existencias = cargar("catalogo.json"), cargar("existencias.json")
    unidades = {p["nombre"]: sum(existencias.get(p["ref"], {}).get("unidades",
                                                                   {}).values())
                for p in catalogo}
    bicis = [p["nombre"] for p in catalogo if p["categoria"].startswith("bicicletas")
             and unidades[p["nombre"]] >= minimo]
    flotas = [b for b in bicis if unidades[b] >= max(minimo, flota)]
    accesorios = [p["nombre"] for p in catalogo
                  if not p["categoria"].startswith("bicicletas")
                  and unidades[p["nombre"]] >= minimo]
    return bicis, flotas, accesorios


def tiene_solucion(ofertas, bicis, flotas, accesorios):
    """Hay productos distintos para todas las ofertas."""
    packs = ofertas.get("taller", 0) + ofertas.get("alquiler", 0)
    if packs > len(accesorios):
        return False
    pedidas = ofertas.get("empresas", 0)
    for elegidas in permutations(flotas, pedidas):
        libres = [b for b in bicis if b not in elegidas]
        if len(libres) >= ofertas.get("ventas", 0):
            return True
    return pedidas == 0 and len(bicis) >= ofertas.get("ventas", 0)


def main():
    folletos = []
    for i, (nombre, fechas, descuento, minimo, flota, ofertas) in enumerate(FOLLETOS, 1):
        bicis, flotas, accesorios = candidatos(minimo, flota)
        assert tiene_solucion(ofertas, bicis, flotas, accesorios), nombre
        folletos.append({"id": f"F{i}", "nombre": nombre, "fechas": fechas,
                         "descuento_maximo": descuento, "unidades_minimas": minimo,
                         "flota": flota, "ofertas": ofertas,
                         "accesorios_posibles": len(accesorios),
                         "packs": ofertas.get("taller", 0) + ofertas.get("alquiler", 0)})
        print(f"F{i} {nombre}: {sum(ofertas.values())} ofertas, "
              f"{folletos[-1]['packs']} packs para {len(accesorios)} accesorios, "
              f"{len(bicis)} bicis ({len(flotas)} para flota)")
    (AQUI / "campanas.json").write_text(
        json.dumps(folletos, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
