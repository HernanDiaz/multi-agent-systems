"""El ejercicio 5 del capítulo 11, el que necesita el modelo: el comprobador de los
especialistas bloqueados, pero mirando solo la última respuesta de cada departamento,
con la semilla 1 y las 20 consultas en las que avisó «solo bloqueos» en alguna semilla.
Guarda las cifras en resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_11/ejercicios.py"""
import importlib
import json
from pathlib import Path

import practica_capitulo as pc

AQUI = Path(__file__).parent
ARCHIVO = AQUI / "resultados_ejercicios.json"
FORMA = "5 última respuesta"


def bloqueados_al_final(traza):
    """Los departamentos cuya última respuesta dice que les falta un dato."""
    ultima = {d: r for d, _, r in pc.consultas(traza)}
    return [d for d, r in ultima.items()
            if pc.BLOQUEO.search(r) or r.strip() in ("", "(sin respuesta)")]


def revisor_al_final(departamentos, manuales):
    def revisar(texto, traza):
        if any(p["agente"] == pc.RECEPCION and p["tipo"] == "aviso" for p in traza):
            return None
        return " ".join(f"{d} dijo que le faltaba un dato: búscalo con otro departamento "
                        f"y vuelve a preguntarle con él."
                        for d in bloqueados_al_final(traza)) or None
    return revisar


def avisadas():
    """Las consultas en las que avisó «solo bloqueos» con alguna de las tres semillas."""
    guardados = json.loads((AQUI / "resultados.json").read_text(encoding="utf-8"))
    return sorted({f["id"] for s in (1, 2, 3)
                   for f in guardados[f"solo bloqueos · semilla {s}"]["filas"] if f["aviso"]})


def main():
    pc.preparar()
    pc.FORMAS[FORMA] = revisor_al_final
    resultados = (json.loads(ARCHIVO.read_text(encoding="utf-8"))
                  if ARCHIVO.exists() else {})
    if FORMA not in resultados:
        modelo = importlib.import_module("modelo").Modelo()
        ids = avisadas()
        casos = [c for c in pc.tienda.consultas() if c["id"] in ids]
        filas = pc.probar(modelo, FORMA, casos, semilla=1)
        resultados[FORMA] = {"resumen": pc.resumen(filas), "filas": filas}
        ARCHIVO.write_text(json.dumps(resultados, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print(FORMA, json.dumps(resultados[FORMA]["resumen"], ensure_ascii=False))


if __name__ == "__main__":
    main()
