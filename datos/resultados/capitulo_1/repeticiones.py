"""Repite con muestreo las comparaciones clave del capítulo 1: agente solo frente al
equipo que reenvía el mensaje, en las dos tiendas, con tres semillas.

Uso, desde la raíz del repositorio: python datos/resultados/capitulo_1/repeticiones.py
Resultados: datos/resultados/capitulo_1/resultados_repeticiones.json (sin las trazas).
"""
import importlib
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import practica_capitulo as p  # noqa: E402

SALIDA = AQUI / "resultados_repeticiones.json"
TEMPERATURA = 0.7      # la recomendada para el modelo, con top_p 0.8 y top_k 20
SEMILLAS = [1, 2, 3]
FORMAS = ["solo", "equipo con el mensaje"]


def main():
    hechos = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    p.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    for nombre, departamentos in p.TIENDAS.items():
        casos = [c for c in p.tienda.consultas() if set(c["deps"]) <= set(departamentos)]
        for semilla in SEMILLAS:
            for forma in FORMAS:
                clave = f"{nombre} · {forma} · semilla {semilla}"
                if clave in hechos:
                    continue
                print(f"== {clave}", flush=True)
                filas = p.probar(modelo, forma, departamentos, casos, TEMPERATURA, semilla)
                hechos[clave] = {"resumen": p.resumen(filas),
                                 "filas": [{k: v for k, v in f.items() if k != "traza"}
                                           for f in filas]}
                SALIDA.write_text(json.dumps(hechos, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    for clave, datos in hechos.items():
        r = datos["resumen"]["total"]
        print(f"{clave:40s} {r['aciertos']}/{r['consultas']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
