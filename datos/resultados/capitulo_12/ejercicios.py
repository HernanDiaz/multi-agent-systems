"""El ejercicio 5 del capítulo 12, el que necesita el modelo: el agente solo con una
instrucción más, que no se rinda sin haber intentado el cambio, en las nueve tareas en
las que el agente solo de la ejecución sin muestreo contestó «NO TERMINADO» sin editar
nada. Guarda las cifras en resultados_ejercicios.json, que son las que citan las
soluciones. Uso, desde la raíz del repositorio: python datos/resultados/capitulo_12/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

AQUI = Path(__file__).parent
ARCHIVO = AQUI / "resultados_ejercicios.json"
FORMA = "5 sin rendirse"
INSISTE = ("No contestes «NO TERMINADO» sin haber intentado el cambio: si dudas de algo, "
           "haz el cambio más razonable según los criterios de aceptación, pruébalo y "
           "corrígelo con lo que digan las pruebas. Tienes herramientas para crear y "
           "editar archivos.")


def sin_rendirse(tarea, espacio, banco, traza):
    """El agente solo de siempre, con la instrucción de intentarlo antes de rendirse."""
    agente = pc.equipo.Agente(
        "programador",
        f"Eres un agente de programación. {pc.REPOSITORIO_TEXTO} Resuelve la petición: "
        f"localiza el código, cámbialo, añade una prueba en tests/ y ejecuta las "
        f"pruebas hasta que pasen. {INSISTE} {pc.CIERRE}",
        pc.herramientas(banco, pc.LECTURA + pc.ESCRITURA + pc.PRUEBAS), max_pasos=30,
        memoria=pc.MEMORIA)
    return (yield from agente.trabajar(pc.encargo(tarea), traza))


def rendidas():
    """Las tareas en las que el agente solo se rindió sin editar ningún archivo."""
    guardados = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
    return [t for t, f in guardados["un agente"]["filas"].items()
            if not f["dice_terminado"] and not any(
                p["tipo"] == "herramienta" and p.get("nombre") in pc.ESCRITURA
                for p in f["traza"])]


def main():
    pc.preparar()
    pc.FORMAS[FORMA] = sin_rendirse
    modelo = importlib.import_module("modelo").Modelo()
    filas = {}
    trabajos = [pc.resolver(FORMA, pc.repo.leer_tarea(t), [], filas) for t in rendidas()]
    pc.equipo.ejecutar(modelo, trabajos, temperatura=0.0)
    ARCHIVO.write_text(json.dumps({FORMA: filas}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
    for t, f in filas.items():
        print(t, "resuelta" if f["resuelta"] else "no resuelta",
              "| dice terminado:", f["dice_terminado"], "| archivos:", f["cambiados"])


if __name__ == "__main__":
    main()
