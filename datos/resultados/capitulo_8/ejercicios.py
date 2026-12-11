"""Los ejercicios del capítulo 8 que necesitan el modelo, sin muestreo y con los cuatro
primeros folletos. El 4: la pizarra con lo libre, con el precio y las unidades de cada
producto libre. El 5: la pizarra en paralelo con 30 pasos por agente en lugar de 20.
El 6: por mensajes, pero pasando solo las ofertas ya registradas.
Guarda las cifras en resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_8/ejercicios.py"""
import collections
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"
PASOS = {"4 lo libre con existencias": 20, "5 treinta pasos": 30, "6 solo las ofertas": 20}


class ConExistencias(pc.Folleto):
    """La pizarra con lo libre, pero cada producto libre lleva su referencia, su
    precio y las unidades del almacén, sumando todas las tallas."""

    def sin_usar(self):
        libres = set(super().sin_usar())
        lista = []
        for ref, producto in pc.tienda.CATALOGO.items():
            if producto["nombre"] in libres:
                almacen = pc.tienda.EXISTENCIAS.get(ref)
                unidades = sum(almacen["unidades"].values()) if almacen else 0
                lista.append(f"{producto['nombre']} ({ref}, {producto['precio']} €, "
                             f"{unidades} unidades)")
        return lista


def con_existencias(folleto, traza):
    registro = ConExistencias(reservar=True, libres=True)
    trabajos = [pc.departamento(d, folleto, registro, pizarra=True)
                .trabajar(pc.encargo(folleto, d), traza) for d in folleto["ofertas"]]
    yield from pc.equipo.en_paralelo(trabajos)
    return registro


def treinta_pasos(folleto, traza):
    registro = pc.Folleto(reservar=True)
    agentes = {d: pc.departamento(d, folleto, registro, pizarra=True)
               for d in folleto["ofertas"]}
    for agente in agentes.values():
        agente.max_pasos = 30
    yield from pc.equipo.en_paralelo([a.trabajar(pc.encargo(folleto, d), traza)
                                      for d, a in agentes.items()])
    return registro


def solo_ofertas(folleto, traza):
    """Uno detrás de otro, y cada uno recibe solo la lista de ofertas registradas."""
    registro = pc.Folleto()
    for d in folleto["ofertas"]:
        texto = pc.encargo(folleto, d, a_la_vez=False)
        if registro.ofertas:
            texto += ("\n\nOfertas que ya han registrado otros departamentos:\n"
                      + "\n".join(f"- {o['departamento']}: {o['productos']} "
                                  f"({o['precio_campana']} €)" for o in registro.ofertas))
        yield from pc.departamento(d, folleto, registro).trabajar(texto, traza)
    return registro


def sin_pasos(filas, pasos):
    """Los agentes que gastaron todos sus pasos."""
    total = 0
    for fila in filas:
        respuestas = collections.Counter(t["agente"] for t in fila["traza"]
                                         if t["tipo"] == "respuesta")
        total += sum(n >= pasos for n in respuestas.values())
    return total


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = (json.loads(ARCHIVO.read_text(encoding="utf-8"))
                  if ARCHIVO.exists() else {})
    pc.FORMAS.update({"4 lo libre con existencias": con_existencias,
                      "5 treinta pasos": treinta_pasos,
                      "6 solo las ofertas": solo_ofertas})
    lista = pc.folletos()[:4]
    for forma, pasos in PASOS.items():
        if forma not in resultados:
            filas, segundos = pc.probar(modelo, forma, lista)
            resultados[forma] = {"resumen": {**pc.resumen(filas, segundos),
                                             "sin_pasos": sin_pasos(filas, pasos)},
                                 "filas": filas}
            ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                               encoding="utf-8")
    for clave, datos in resultados.items():
        print(f"{clave:28s} {json.dumps(datos['resumen'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
