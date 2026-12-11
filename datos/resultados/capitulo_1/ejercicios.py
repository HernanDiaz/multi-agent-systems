"""Ejecuta los ejercicios con código del capítulo 1 y guarda sus cifras.

Uso, desde la raíz del repositorio: python datos/resultados/capitulo_1/ejercicios.py
Resultados: datos/resultados/capitulo_1/resultados_ejercicios.json, que citan las soluciones.
"""
import importlib
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import practica_capitulo as p  # noqa: E402

SALIDA = AQUI / "resultados_ejercicios.json"
PEQUENA, COMPLETA = p.TIENDAS["pequeña"], p.TIENDAS["completa"]

# Ejercicio 6: cinco consultas nuevas que mezclan el alquiler con el taller o con ventas
NUEVAS = [
    {"id": "N1", "deps": ["alquiler", "taller"], "respuesta": 34.5,
     "peticion": "Alquilé una eléctrica sin el seguro y se ha roto el cable del cambio. "
                 "¿Cuánto me cobráis por la reparación?"},
    {"id": "N2", "deps": ["alquiler", "taller"], "respuesta": 50,
     "peticion": "Alquilé una bici de montaña con el seguro y, en una caída, hay que "
                 "cambiarle la cubierta y la cámara. ¿Cuánto tengo que pagar?"},
    {"id": "N3", "deps": ["alquiler", "ventas"], "respuesta": 71,
     "peticion": "Quiero comprar en la tienda el Casco Ciudad en talla M y alquilar una "
                 "bici urbana todo el día este sábado 10 de octubre. ¿Cuánto pago en total?"},
    {"id": "N4", "deps": ["alquiler"], "respuesta": "no",
     "peticion": "¿Podemos alquilar dos eléctricas todo el día este domingo 11 de octubre?"},
    {"id": "N5", "deps": ["alquiler"], "respuesta": 102.5,
     "peticion": "Queremos hacer la ruta Senda del Oso el sábado 17 de octubre dos adultos y "
                 "un niño de 12 años, y uno de los adultos quiere ir en eléctrica. ¿Cuánto "
                 "pagamos en total?"},
]


def solo_con_manuales(departamentos_manuales, departamentos_herramientas):
    """Ejercicio 4: el agente solo con las herramientas de unos departamentos y los
    manuales de otros."""
    agente = p.agente_solo(departamentos_manuales)
    agente.herramientas = {h.__name__: h
                           for h in p.tienda.herramientas_de(departamentos_herramientas)}
    agente.esquemas = [h.esquema for h in agente.herramientas.values()]
    return agente


def recepcion_que_pregunta(departamentos, traza, mensaje):
    """Ejercicio 7: la recepción no puede responder sin consultar a atención al
    cliente si el mensaje nombra a un cliente («Soy …»). Lo comprueba el programa."""
    agente = p.recepcion(departamentos, traza, mensaje)

    def revisar(respuesta, traza):
        if not re.search(r"\bSoy [A-ZÁÉÍÓÚ]", mensaje):
            return None
        consultas = [t for t in traza if t["tipo"] == "herramienta"
                     and t["agente"] == "recepcion" and t["nombre"] == "consultar"]
        if any(p.tienda.normalizar(t["argumentos"].get("departamento", "")).strip()
               == "atencion" for t in consultas):
            return None
        return ("Antes de responder, consulta a atención al cliente los datos de este "
                "cliente (ciudad, pedidos) que puedan cambiar la respuesta.")
    agente.revisar = revisar
    return agente


def enrutador(departamentos, mensaje, traza):
    """Ejercicio 8: un agente elige el departamento y el especialista responde al
    cliente directamente, con el mensaje entero."""
    elegido = {}

    @p.equipo.herramienta("Elige el departamento que debe atender al cliente.",
                          departamento=f"Uno de: {', '.join(departamentos)}")
    def elegir_departamento(departamento):
        clave = p.tienda.normalizar(departamento).strip()
        if clave not in departamentos:
            return {"error": f"Usa uno de: {', '.join(departamentos)}."}
        elegido["departamento"] = clave
        return {"elegido": clave}

    lista = "; ".join(f"{d}: {p.QUE_HACE[d]}" for d in departamentos)
    router = p.equipo.Agente(
        "enrutador", f"Eres la entrada de Ciclos Norte. Lee el mensaje del cliente y "
                     f"elige con elegir_departamento el departamento que debe atenderlo. "
                     f"Departamentos: {lista}.", [elegir_departamento], max_pasos=3)
    yield from router.trabajar(mensaje, traza)
    departamento = elegido.get("departamento", departamentos[0])
    especialista = p.especialista(departamento)
    especialista.instrucciones = (especialista.instrucciones.replace(
        "Recibes preguntas de la recepción de la tienda", "Atiendes directamente a "
        "los clientes que te pasa la entrada de la tienda") + "\n\n" + p.FORMATO)
    return (yield from especialista.trabajar(mensaje, traza))


def probar_trabajos(modelo, nombre, casos, crear):
    trazas = [[] for _ in casos]
    finales = p.equipo.ejecutar(modelo, [crear(c, t) for c, t in zip(casos, trazas)])
    filas = [{"id": c["id"], "departamentos": c["deps"], "esperada": c["respuesta"],
              "respuesta": f, "acierta": p.tienda.acierta(f, c["respuesta"]),
              **p.equipo.gasto(t)} for c, f, t in zip(casos, finales, trazas)]
    print(f"  {nombre}: {sum(f['acierta'] for f in filas)}/{len(filas)}", flush=True)
    return {"resumen": p.resumen(filas), "filas": filas}


def main():
    hechos = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    p.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    todas = p.tienda.consultas()
    pequena = [c for c in todas if set(c["deps"]) <= set(PEQUENA)]
    una_completa = [c for c in todas if len(c["deps"]) == 1]
    varias_pequena = [c for c in pequena if len(c["deps"]) > 1]
    tareas = {
        "4_solo_14_herramientas_3_manuales": (pequena, lambda c, t: solo_con_manuales(
            PEQUENA, COMPLETA).trabajar(c["peticion"], t)),
        "6_nuevas_solo": (NUEVAS, lambda c, t: p.agente_solo(COMPLETA).trabajar(
            c["peticion"], t)),
        "6_nuevas_equipo_mensaje": (NUEVAS, lambda c, t: p.recepcion(
            COMPLETA, t, c["peticion"]).trabajar(c["peticion"], t)),
        "7_recepcion_que_pregunta": (varias_pequena, lambda c, t: recepcion_que_pregunta(
            PEQUENA, t, c["peticion"]).trabajar(c["peticion"], t)),
        "8_enrutador": (una_completa, lambda c, t: enrutador(COMPLETA, c["peticion"], t)),
    }
    for nombre, (casos, crear) in tareas.items():
        if nombre in hechos:
            continue
        print(f"== {nombre}", flush=True)
        hechos[nombre] = probar_trabajos(modelo, nombre, casos, crear)
        SALIDA.write_text(json.dumps(hechos, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    for nombre, datos in hechos.items():
        r = datos["resumen"]["total"]
        print(f"{nombre:36s} {r['aciertos']}/{r['consultas']}  llamadas {r['llamadas']}"
              f"  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
