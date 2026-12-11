"""Ejercicios con GPU del capítulo 6. Guarda sus cifras en resultados_ejercicios.json,
que son las que citan las soluciones.

Ejercicio 5: el enjambre con trozos de 5 y de 20 reseñas.
Ejercicio 6: un enjambre en el que cada lector cuenta las quejas de su trozo, en
lugar de etiquetarlas, y el programa suma las cuentas.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_6/ejercicios.py
"""
import importlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import practica_capitulo as pc  # noqa: E402


def contador():
    """Un lector que no etiqueta: cuenta las quejas de su trozo por tema."""
    return pc.equipo.Agente(
        "contador",
        "Lees reseñas de clientes de Ciclos Norte, una tienda de bicicletas. "
        f"{pc.TEMAS_EXPLICADOS} Responde solo con un JSON con el número de reseñas "
        "que se quejan de cada tema: entrega, montaje, taller, atencion y precio.",
        max_pasos=1)


def enjambre_que_cuenta(todas, traza, tamano=10):
    """Cada lector cuenta su trozo (map) y el programa suma las cuentas (reduce)."""
    textos = yield from pc.equipo.en_paralelo(
        [contador().trabajar(pc.como_texto(t), traza) for t in pc.trozos(todas, tamano)])
    total = Counter()
    for texto in textos:
        try:
            cuentas = json.loads(re.search(r"\{.*\}", texto, re.S).group())
            total.update({t: int(cuentas.get(t, 0)) for t in pc.TEMAS})
        except (AttributeError, ValueError, TypeError):
            pass                          # un trozo ilegible no suma nada
    return {"quejas": {t: total[t] for t in pc.TEMAS}, "productos": []}, {}


def main(archivo=AQUI / "resultados_ejercicios.json"):
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    todas = pc.resenas()
    pc.FORMAS.update({"enjambre, trozos de 5": lambda r, t: pc.enjambre(r, t, 5),
                      "enjambre, trozos de 20": lambda r, t: pc.enjambre(r, t, 20),
                      "enjambre que cuenta": enjambre_que_cuenta})
    resultados = {}
    for forma in ("enjambre, trozos de 5", "enjambre, trozos de 20",
                  "enjambre que cuenta"):
        inicio = time.time()
        resultados[forma] = pc.probar(modelo, forma, todas)
        print(f"{forma}: {time.time() - inicio:.0f} s", flush=True)
    Path(archivo).write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                             encoding="utf-8")


if __name__ == "__main__":
    main()
