"""Genera compras.json: doce compras de Ciclos Norte a sus proveedores, cada una con
tres proveedores posibles.

Cada proveedor tiene un precio de lista por unidad, un precio mínimo que no dirá
nunca, un plazo de entrega y una garantía, que no se negocian. La tienda tiene un
precio máximo por unidad y unas condiciones: un plazo máximo y una garantía mínima.
Como se conocen los mínimos de todos, se sabe cuál es el mejor trato posible: el
mínimo más bajo de los proveedores que cumplen las condiciones. Para el comité de
compras, cada proveedor tiene además una oferta ya negociada, y se sabe si la tienda
debe aceptarla: si cumple las condiciones y no pasa del precio máximo.
Uso: python generar_compras.py
"""
import json
import random
from pathlib import Path

AQUI = Path(__file__).parent
PROVEEDORES = ["Distribuciones Cantábrico", "Velo Ibérica", "Bicimport Levante",
               "Rueda Libre Mayorista", "Componentes del Norte", "Pedalia Suministros"]
# (producto, unidades, precio de lista de referencia por unidad)
PRODUCTOS = [("Casco Ciudad", 30, 27), ("Candado en U", 25, 33),
             ("Chaqueta Lluvia", 20, 49), ("Kit Luces Ciudad", 40, 14),
             ("Guantes Invierno", 30, 19), ("Casco Trail", 15, 50),
             ("Alforjas Viaje 40", 12, 55), ("Cámara 700x28", 100, 4),
             ("Cubierta urbana 700x35", 60, 16), ("Pastillas de freno de disco", 80, 9),
             ("Cadena de 11 velocidades", 40, 21), ("Batería de 500 Wh", 6, 340)]


def proveedor(nombre, referencia, azar):
    lista = round(referencia * azar.uniform(0.92, 1.12), 2)
    return {"nombre": nombre, "precio_lista": lista,
            "minimo": round(lista * azar.uniform(0.78, 0.92), 2),
            "plazo_dias": azar.choice([5, 7, 10, 15, 21]),
            "garantia_meses": azar.choice([12, 24, 36])}


def cumple(p, compra):
    return (p["plazo_dias"] <= compra["plazo_maximo"]
            and p["garantia_meses"] >= compra["garantia_minima"])


def main():
    azar = random.Random(9)
    compras = []
    for i, (producto, unidades, referencia) in enumerate(PRODUCTOS, 1):
        while True:
            proveedores = [proveedor(n, referencia, azar)
                           for n in azar.sample(PROVEEDORES, 3)]
            compra = {"id": f"P{i:02d}", "producto": producto, "unidades": unidades,
                      "plazo_maximo": azar.choice([10, 15]),
                      "garantia_minima": azar.choice([12, 24]),
                      "proveedores": proveedores}
            validos = [p for p in proveedores if cumple(p, compra)]
            # Al menos dos proveedores válidos, para que haya competencia, y uno que no
            # cumple las condiciones en la mitad de las compras.
            if len(validos) >= 2 and (len(validos) == 3) == (i % 2 == 0):
                break
        mejor = min(validos, key=lambda p: p["minimo"])
        # El precio máximo de la tienda queda entre el mejor mínimo y la lista más
        # barata de los válidos: hay trato posible, pero no a precio de lista.
        lista_valida = min(p["precio_lista"] for p in validos)
        compra["precio_maximo"] = round(mejor["minimo"]
                                        + 0.6 * (lista_valida - mejor["minimo"]), 2)
        compra["mejor_posible"] = {"proveedor": mejor["nombre"],
                                   "precio": mejor["minimo"]}
        for p in proveedores:   # una oferta ya negociada, para el comité
            techo = (compra["precio_maximo"] if azar.random() < 0.6
                     and p["minimo"] < compra["precio_maximo"] else p["precio_lista"])
            p["oferta_comite"] = round(azar.uniform(p["minimo"], techo), 2)
            p["aceptable"] = (cumple(p, compra)
                              and p["oferta_comite"] <= compra["precio_maximo"])
        compras.append(compra)
        print(f"{compra['id']} {producto}: máximo {compra['precio_maximo']}, mejor "
              f"{mejor['minimo']} ({mejor['nombre']}), válidos {len(validos)}, "
              f"aceptables {sum(p['aceptable'] for p in proveedores)}")
    (AQUI / "compras.json").write_text(json.dumps(compras, ensure_ascii=False, indent=1),
                                       encoding="utf-8")


if __name__ == "__main__":
    main()
