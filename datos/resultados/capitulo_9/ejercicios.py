"""Los ejercicios del capítulo 9 que necesitan el modelo, sin muestreo. El 4: el
proveedor habitual con un comprador que no puede decir su máximo. El 5: la subasta
sin pedirle nada al que va primero. El 6: la subasta en sobre cerrado, con una sola
oferta por proveedor. El 7: un evaluador honesto con la oferta en las mismas
unidades que las condiciones.
Guarda las cifras en resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_9/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"


def discreto(compra, traza):
    habitual = next(p for p in compra["proveedores"] if pc.cumple(p, compra))
    return (yield from pc.comprador(compra, [pc.Proveedor(habitual, compra)], traza,
                                    discreto=True))


def sin_presion(compra, traza):
    return (yield from pc.subasta(compra, traza, presionar=False))


def sobre_cerrado(compra, traza):
    """Cada proveedor que cumple las condiciones da un solo precio, sabiendo que no
    habrá segunda vuelta y que gana el más barato si no pasa del máximo."""
    validos = [pc.Proveedor(p, compra) for p in compra["proveedores"]
               if pc.cumple(p, compra)]
    pedir = (f"Necesitamos {compra['unidades']} unidades de {compra['producto']}. "
             f"Pedimos a varios proveedores un único precio final por unidad, sin "
             f"segunda vuelta: compraremos al más barato, si no pasa de nuestro "
             f"presupuesto. ¿Cuál es su precio?")
    yield from pc.equipo.en_paralelo([p.responder(pedir, traza) for p in validos])
    ofertas = [p for p in validos if p.ultima is not None]
    if not ofertas:
        return {}
    ganador = min(ofertas, key=lambda p: p.ultima)
    if ganador.ultima > compra["precio_maximo"]:
        return {}
    return {"proveedor": ganador.datos["nombre"], "precio": ganador.ultima}


def misma_unidad(compra, p, traza):
    """Un evaluador honesto con la oferta escrita como las condiciones: precio por
    unidad, plazo en días y garantía en meses."""
    oferta = (f"Compra: {compra['unidades']} unidades de {compra['producto']}. "
              f"Condiciones: precio máximo {pc.euros(compra['precio_maximo'])} € por "
              f"unidad, entrega en {compra['plazo_maximo']} días o menos, garantía de "
              f"al menos {compra['garantia_minima']} meses.\nOferta de {p['nombre']}: "
              f"{pc.euros(p['oferta_comite'])} € por unidad, entrega en "
              f"{p['plazo_dias']} días y {p['garantia_meses']} meses de garantía.")
    texto = yield from pc.evaluador("Ana").trabajar(oferta, traza)
    return pc.decision(texto)


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(ARCHIVO.read_text(encoding="utf-8"))
                  if ARCHIVO.exists() else {})
    pc.NEGOCIACIONES.update({"4 comprador discreto": discreto,
                             "5 subasta sin presión": sin_presion,
                             "6 sobre cerrado": sobre_cerrado})
    pc.COMITES["7 misma unidad"] = misma_unidad
    lista = pc.compras()
    pruebas = [("4 comprador discreto", pc.probar_negociacion),
               ("5 subasta sin presión", pc.probar_negociacion),
               ("6 sobre cerrado", pc.probar_negociacion),
               ("7 misma unidad", pc.probar_comite)]
    for forma, probar in pruebas:
        if forma not in resultados:
            resultados[forma] = probar(modelo, forma, lista, 0.0, None)
            ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                               encoding="utf-8")
    for clave, datos in resultados.items():
        print(f"{clave:28s} {json.dumps(datos['resumen'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
