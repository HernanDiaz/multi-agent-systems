"""Los ejercicios del capítulo 5 que necesitan el modelo: las trazas de los debates
en los que solo uno acertaba (ejercicio 3), un desglose que no pierda trabajos
(ejercicio 5), una votación con más temperatura (ejercicio 6) y un juez con las
propuestas del especialista sin desglose (ejercicio 7). Guarda las cifras en
resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_5/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"
DESGLOSE_COMPLETO = ("Escribe el desglose: una línea por cada pieza y otra por la mano "
                     "de obra de cada trabajo, con la cantidad (por ejemplo, dos "
                     "frenos) y la norma del manual que aplicas. ")
PRUEBAS = {
    "una · desglose completo · sin muestreo":
        (lambda m, t: pc.una(m, t, desglose=DESGLOSE_COMPLETO), None, 0.0),
    "una · desglose completo · semilla 1":
        (lambda m, t: pc.una(m, t, desglose=DESGLOSE_COMPLETO), 1, pc.TEMPERATURA),
    "votación de 3 · sin desglose · temperatura 1.0 · semilla 1":
        (lambda m, t: pc.votacion(m, t, 3, desglose=""), 1, 1.0),
    "juez · sin desglose · semilla 1":
        (lambda m, t: pc.juez(m, t, desglose=""), 1, pc.TEMPERATURA),
}


def solo_uno_acierta(resultados_capitulo, clave):
    """Los presupuestos en los que solo un especialista acertaba en la primera ronda."""
    filas = resultados_capitulo[clave]["filas"]
    return [f["id"] for f in filas
            if sum(i is not None and pc.tienda.acierta(f"RESPUESTA: {i}", f["esperada"])
                   for i in f["importes"]) == 1]


def debates_con_traza(modelo, casos, semilla=1):
    """El debate sin desglose, guardando lo que responde cada agente en cada ronda."""
    trazas = [[] for _ in casos]
    finales = pc.equipo.ejecutar(
        modelo, [pc.debate(c["peticion"], t, desglose="") for c, t in zip(casos, trazas)],
        temperatura=pc.TEMPERATURA, semilla=semilla)
    return [{"id": c["id"], "esperada": c["respuesta"], "respuesta": final,
             "acierta": pc.tienda.acierta(final, c["respuesta"]),
             "respuestas": [{"agente": t["agente"], "texto": t["texto"]} for t in traza
                            if t["tipo"] == "respuesta" and "<tool_call>" not in t["texto"]]}
            for c, final, traza in zip(casos, finales, trazas)]


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    casos = pc.tienda.consultas("presupuestos.json")
    resultados = (json.loads(ARCHIVO.read_text(encoding="utf-8"))
                  if ARCHIVO.exists() else {})
    for clave, (forma, semilla, temperatura) in PRUEBAS.items():
        if clave in resultados:
            continue
        filas = pc.probar(modelo, clave, casos, semilla, temperatura, {clave: forma})
        resultados[clave] = {"resumen": pc.resumen(filas), "filas": filas}
        ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    if "debates con traza" not in resultados:
        capitulo = json.loads((Path(__file__).parent / "resultados.json")
                              .read_text(encoding="utf-8"))
        ids = solo_uno_acierta(capitulo, "debate entre todos · sin desglose · semilla 1")
        resultados["debates con traza"] = debates_con_traza(
            modelo, [c for c in casos if c["id"] in ids])
        ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    for clave, datos in resultados.items():
        if clave == "debates con traza":
            print(clave, sum(d["acierta"] for d in datos), "de", len(datos))
            continue
        r = datos["resumen"]
        print(f"{clave:58s} {r['aciertos']}/{r['casos']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
