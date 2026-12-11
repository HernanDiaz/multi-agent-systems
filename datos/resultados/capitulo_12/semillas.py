"""Las formas que el capítulo compara con tres semillas, con muestreo (temperatura
0,7): el agente solo, el equipo con probador y revisor y el equipo con los cambios a
la vista. Se guardan en el mismo resultados.json, con la semilla en la clave, y se
reanudan si se cortan.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_12/semillas.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados.json"


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    resultados = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    for semilla in (1, 2, 3):
        for forma in (
                "un agente", "con probador y revisor", "con los cambios a la vista"):
            clave = f"{forma} · semilla {semilla}"
            if len(resultados.get(clave, {}).get("filas", {})) < len(pc.TAREAS):
                pc.probar(modelo, forma, resultados, clave, ARCHIVO, temperatura=0.7,
                          semilla=semilla)
                ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                                   encoding="utf-8")


if __name__ == "__main__":
    main()
