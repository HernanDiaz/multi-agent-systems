"""El ejercicio del capítulo 3 que necesita el modelo (ejercicio 6): un supervisor que
encarga cada tarea con la herramienta encargar, con el departamento en un argumento
aparte, como la recepción. Los 20 encargos, sin muestreo. Guarda las cifras en
resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_3/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"


def supervisor_por_departamento(mensaje, traza):
    """El supervisor sin revisar, con una tarea por llamada y el departamento aparte."""
    lista = "; ".join(f"{d}: {pc.QUE_HACE[d]}" for d in pc.DEPARTAMENTOS)

    @pc.equipo.herramienta(f"Encarga una tarea a un departamento y devuelve su "
                           f"resultado. Departamentos: {lista}.",
                           departamento=f"Uno de: {', '.join(pc.DEPARTAMENTOS)}",
                           tarea="La tarea, con el dato exacto que se necesita")
    def encargar(departamento, tarea):
        clave = pc.tienda.normalizar(departamento).strip()
        if clave not in pc.DEPARTAMENTOS:
            return {"error": f"Departamento desconocido: usa "
                             f"{', '.join(pc.DEPARTAMENTOS)}."}
        respuesta = yield from pc.especialista(clave).trabajar(
            pc.solo_su_parte(mensaje, tarea), traza)
        return {"departamento": clave,
                "resultado": pc.tienda.respuesta_final(respuesta) or "(sin resultado)",
                "explicacion": respuesta or "(sin respuesta)"}

    instrucciones = (
        f"Eres el supervisor de atención al cliente de Ciclos Norte. "
        f"{pc.presentacion()} No tienes datos propios: el trabajo lo hacen los "
        f"especialistas de cada departamento. Trabajas así. Primero, divide el mensaje "
        f"del cliente en tareas, una por departamento, y encárgalas todas en la misma "
        f"respuesta, con una llamada a encargar para cada una. {pc.JUNTAR}{pc.FORMATO}")
    return pc.equipo.Agente("supervisor", instrucciones,
                            [encargar] + pc.tienda.COMUNES, max_pasos=10)


PRUEBAS = {"supervisor por departamento":
           lambda m, t: supervisor_por_departamento(m, t).trabajar(m, t)}


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    hechos = json.loads(ARCHIVO.read_text(encoding="utf-8")) if ARCHIVO.exists() else {}
    encargos = pc.tienda.consultas("encargos.json")
    for nombre, forma in PRUEBAS.items():
        if nombre in hechos:
            continue
        pc.FORMAS[nombre] = forma
        filas = pc.probar(modelo, nombre, encargos)
        hechos[nombre] = {"resumen": pc.resumen(filas), "filas": filas}
        ARCHIVO.write_text(json.dumps(hechos, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    for nombre, datos in hechos.items():
        r = datos["resumen"]["encargos"]
        print(f"{nombre:30s} encargos {r['aciertos']}/{r['casos']}  llamadas "
              f"{r['llamadas']}  rondas {r['rondas']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
