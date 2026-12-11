"""Los ejercicios del capítulo 2 que necesitan el modelo: el protocolo con las
tarjetas sin ejemplos (ejercicio 6) y los límites de los departamentos con un solo
campo (ejercicio 7). Las 61 consultas, con la semilla 1. Guarda las cifras en
resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_2/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"
PRUEBAS = {
    "protocolo con tarjetas sin ejemplos":
        lambda m, t: pc.recepcion_protocolo(m, t, con_ejemplos=False),
    "límites: solo lo que necesita":
        lambda m, t: pc.recepcion_libre(m, t, con_limites=True, campos=("necesita",)),
    "límites: solo lo que no hace":
        lambda m, t: pc.recepcion_libre(m, t, con_limites=True, campos=("no_hace",)),
}


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    hechos = json.loads(ARCHIVO.read_text(encoding="utf-8")) if ARCHIVO.exists() else {}
    casos = pc.tienda.consultas()
    for nombre, forma in PRUEBAS.items():
        if nombre in hechos:
            continue
        pc.FORMAS[nombre] = forma
        filas = pc.probar(modelo, nombre, casos, temperatura=0.7, semilla=1)
        hechos[nombre] = {"resumen": pc.resumen(filas), "filas": filas}
        ARCHIVO.write_text(json.dumps(hechos, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    for nombre, datos in hechos.items():
        r = datos["resumen"]["total"]
        print(f"{nombre:40s} {r['aciertos']}/{r['consultas']}  necesarios "
              f"{r['todos_los_necesarios']}  innecesarias {r['innecesarias']}  "
              f"tokens {r['tokens']}")


if __name__ == "__main__":
    main()
