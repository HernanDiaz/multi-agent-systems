"""Los proyectos del capítulo 12 (ejercicios 6 y 7), con la semilla 3 y temperatura
0,7, la ejecución en la que el equipo con los cambios a la vista resolvió menos:

- 6: el equipo con los cambios a la vista, con un programador que edita por partes
  en lugar de reescribir archivos enteros (las llamadas que se cortan a los 600
  tokens). Y, como casi todas las llamadas cortadas resultan ser archivos de pruebas
  reescritos enteros, otra versión que le dice cómo añadir una prueba sin hacerlo.
- 7: el equipo con los cambios a la vista y el presupuesto del paso 4.

Guarda las cifras en resultados_ejercicios.json, junto a las del ejercicio 5, y se
reanuda si se corta. Uso, desde la raíz del repositorio:
python datos/resultados/capitulo_12/proyectos.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"
SEMILLA = 3
POR_PARTES = ("Para cambiar un archivo que ya existe usa siempre editar, con un trozo "
              "pequeño cada vez; no lo reescribas entero con crear_archivo, que solo es "
              "para archivos nuevos y cortos. Si el plan trae el código entero, cópialo "
              "en varias ediciones pequeñas.")
PRUEBA_AL_FINAL = (
    "Para añadir una prueba, no reescribas nunca el archivo de pruebas: léelo y usa "
    "editar con buscar igual a sus dos o tres últimas líneas y poner igual a esas "
    "mismas líneas seguidas de la prueba nueva. Añade una sola prueba en cada "
    "edición, corta.")


def programador_con(banco, instruccion):
    """El programador del equipo, con una instrucción más."""
    return pc.equipo.Agente(
        "programador",
        f"Eres el programador de un equipo. {pc.REPOSITORIO_TEXTO} Recibes la petición, "
        f"el plan y, si es una segunda vuelta, las notas del revisor. Haz los cambios, "
        f"añade la prueba en tests/ y ejecuta las pruebas hasta que pasen. {instruccion} "
        f"{pc.CIERRE}",
        pc.herramientas(banco, pc.LECTURA + pc.ESCRITURA + pc.PRUEBAS), max_pasos=24,
        memoria=pc.MEMORIA)


def equipo_con(instruccion, tarea, espacio, banco, traza, vueltas=3):
    """El equipo con los cambios a la vista del paso 5, con el programador nuevo."""
    plan = yield from pc.planificador(banco).trabajar(pc.encargo(tarea), traza)
    notas = ""
    for vuelta in range(1, vueltas + 1):
        respuesta = yield from programador_con(banco, instruccion).trabajar(
            f"{pc.encargo(tarea)}\n\nPlan:\n{plan}{notas}", traza)
        cambiados, vista = pc.a_la_vista(espacio, banco)
        if not cambiados:
            decision = "DEVUELTO: no has cambiado ningún archivo."
        else:
            informe = yield from pc.probador(banco, espacio).trabajar(
                f"{pc.encargo(tarea)}\n\nEl programador dice:\n{respuesta}{vista}", traza)
            decision = yield from pc.revisor(banco, espacio).trabajar(
                f"{pc.encargo(tarea)}\n\nInforme del probador:\n{informe}{vista}", traza)
        traza.append({"agente": "equipo", "tipo": "vuelta", "vuelta": vuelta,
                      "aprobado": pc.aprobado(decision)})
        if pc.aprobado(decision):
            return respuesta
        notas = (f"\n\nEs la vuelta {vuelta + 1}. El revisor lo devolvió con estas "
                 f"notas:\n{decision}\n\nEl código está como lo dejaste.")
    return "NO TERMINADO: el revisor lo ha devuelto en todas las vueltas."


def con_presupuesto(tarea, espacio, banco, traza):
    """El equipo con los cambios a la vista y el presupuesto del paso 4."""
    return (yield from pc.con_revision(tarea, espacio, banco, traza,
                                       presupuesto=pc.PRESUPUESTO, mostrar=True))


def main():
    pc.preparar()
    pc.FORMAS["6 editar por partes"] = lambda t, e, b, tr: equipo_con(
        POR_PARTES, t, e, b, tr)
    pc.FORMAS["6 prueba al final"] = lambda t, e, b, tr: equipo_con(
        PRUEBA_AL_FINAL, t, e, b, tr)
    pc.FORMAS["7 vista con presupuesto"] = con_presupuesto
    modelo = importlib.import_module("modelo").Modelo()
    resultados = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    for forma in ("6 editar por partes", "7 vista con presupuesto", "6 prueba al final"):
        clave = f"{forma} · semilla {SEMILLA}"
        if len(resultados.get(clave, {}).get("filas", {})) < len(pc.TAREAS):
            pc.probar(modelo, forma, resultados, clave, ARCHIVO, temperatura=0.7,
                      semilla=SEMILLA)
            ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                               encoding="utf-8")


if __name__ == "__main__":
    main()
