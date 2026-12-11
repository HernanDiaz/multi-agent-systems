"""Los ejercicios del capítulo 4 que necesitan el modelo. El 6: los tres roles, con
el plazo de la revisión gratuita calculado por el programa y añadido a la ficha
antes de que la lea el rol de las condiciones. El 7: los tres roles, con el apartado
de la revisión gratuita también a la vista de quien calcula. Los 30 presupuestos,
sin muestreo.
Guarda las cifras en resultados_ejercicios.json, que son las que citan las soluciones.
Uso, desde la raíz del repositorio: python datos/resultados/capitulo_4/ejercicios.py"""
import calendar
import datetime
import importlib
import json
import re
from pathlib import Path

import practica_capitulo as pc

ARCHIVO = Path(__file__).parent / "resultados_ejercicios.json"


def seis_meses_despues(fecha):
    """El mismo día seis meses después (o el último día de ese mes)."""
    mes = fecha.month + 6
    anio, mes = fecha.year + (mes - 1) // 12, (mes - 1) % 12 + 1
    return datetime.date(anio, mes, min(fecha.day, calendar.monthrange(anio, mes)[1]))


def con_plazo(ficha):
    """Añade a la ficha una línea con el plazo de la primera revisión gratuita, si
    hay una fecha de entrega."""
    fecha = re.search(r"fecha de entrega:\s*\**\s*(\d{4}-\d{2}-\d{2})", ficha)
    if not fecha:
        return ficha
    entrega = datetime.date.fromisoformat(fecha.group(1))
    fin = seis_meses_despues(entrega)
    hoy = datetime.date.fromisoformat(pc.tienda.HOY)
    estado = "hoy está dentro del plazo" if hoy <= fin else "el plazo ya ha pasado"
    return (f"{ficha}\nplazo de la primera revisión gratuita: hasta el "
            f"{fin.isoformat()}; {estado} (calculado por el programa)")


def tres_roles_con_plazo(mensaje, traza):
    """Los tres roles del capítulo, con el plazo calculado entre el primero y el
    segundo."""
    ficha = yield from pc.toma_de_datos().trabajar(
        f"Mensaje del cliente: «{mensaje}»", traza)
    ficha = con_plazo(ficha or "")
    normas = yield from pc.condiciones().trabajar(f"Ficha de entrada:\n{ficha}", traza)
    return (yield from pc.presupuestador().trabajar(
        f"Mensaje del cliente: «{mensaje}»\n\nFicha de entrada:\n{ficha}\n\n"
        f"Condiciones que se aplican:\n{normas}", traza))


def tres_roles_con_apartado_2(mensaje, traza):
    """Los tres roles del capítulo, con el apartado 2 del manual (la revisión
    gratuita y su descuento) también en las instrucciones de quien calcula."""
    ficha = yield from pc.toma_de_datos().trabajar(
        f"Mensaje del cliente: «{mensaje}»", traza)
    normas = yield from pc.condiciones().trabajar(f"Ficha de entrada:\n{ficha}", traza)
    return (yield from pc.presupuestador(vistos=(1, 2, 4)).trabajar(
        f"Mensaje del cliente: «{mensaje}»\n\nFicha de entrada:\n{ficha}\n\n"
        f"Condiciones que se aplican:\n{normas}", traza))


PRUEBAS = {"tres roles con plazo": tres_roles_con_plazo,
           "tres roles con el apartado 2": tres_roles_con_apartado_2}


def main():
    pc.preparar()
    modelo = importlib.import_module("modelo").Modelo()
    hechos = json.loads(ARCHIVO.read_text(encoding="utf-8")) if ARCHIVO.exists() else {}
    casos = pc.tienda.consultas("presupuestos.json")
    for nombre, forma in PRUEBAS.items():
        if nombre in hechos:
            continue
        pc.FORMAS[nombre] = forma
        filas = pc.probar(modelo, nombre, casos)
        hechos[nombre] = {"resumen": pc.resumen(filas), "filas": filas}
        ARCHIVO.write_text(json.dumps(hechos, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    for nombre, datos in hechos.items():
        r = datos["resumen"]
        print(f"{nombre:24s} {r['aciertos']}/{r['casos']}  con normas "
              f"{r['con_normas']}/{r['casos_con_normas']}  llamadas {r['llamadas']}  "
              f"tokens {r['tokens']}  fallos {r['fallos']}")


if __name__ == "__main__":
    main()
