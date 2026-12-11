"""Genera presupuestos.json: presupuestos de taller con su importe exacto.

Cada caso se describe con campos (bicicleta, compra, servicio, trabajos, urgencia,
recogida, batería) y el importe lo calcula presupuesto(), que aplica el manual del
taller. Así las respuestas no dependen de cuentas a mano.
Uso: python generar_presupuestos.py
"""
import json
from datetime import date
from pathlib import Path

AQUI = Path(__file__).parent
TALLER = json.loads((AQUI.parent / "tienda" / "taller.json").read_text(encoding="utf-8"))
HOY = date(2026, 10, 8)
HORA = TALLER["tarifa_hora"]
DESGASTE = {"cambiar cámara", "cambiar cubierta", "cambiar pastillas de freno (una rueda)",
            "cambiar cadena", "cambiar cable de cambio", "cambiar cable de freno",
            "cambiar piñón"}
EN_LA_COMPLETA = {"purgar freno hidráulico (uno)", "centrar rueda (una)"}


def meses_despues(fecha, meses):
    m = fecha.month - 1 + meses
    return date(fecha.year + m // 12, m % 12 + 1, fecha.day)


def pieza(trabajo, caso):
    nombre = TALLER["trabajos"][trabajo]["pieza"]
    if nombre == "cubierta":
        return {"urbana": "cubierta urbana", "montaña": "cubierta de montaña",
                "carretera": "cubierta de carretera"}[caso["tipo"]]
    if nombre == "cadena":
        return ("cadena de 11 o 12 velocidades" if caso["velocidades"] >= 11
                else "cadena de 9 o 10 velocidades")
    return nombre


NORMAS = ["revisión gratuita", "descuento de desgaste", "incluido en la completa",
          "garantía de la batería", "suplemento eléctrico", "urgencia", "recogida"]


def presupuesto(caso, olvidar=()):
    """El importe de la visita según el manual del taller. Con olvidar, el importe
    que saldría si no se aplicara alguna de las NORMAS: sirve para diagnosticar
    qué norma se ha saltado una respuesta equivocada."""
    entrega = date.fromisoformat(caso["entrega"]) if caso.get("entrega") else None
    en_plazo = entrega is not None and HOY <= meses_despues(entrega, 6)
    en_garantia = entrega is not None and HOY <= meses_despues(entrega, 24)
    primera = (en_plazo and not caso.get("revision_usada")
               and "revisión gratuita" not in olvidar)
    servicio = caso.get("servicio")
    total_servicio = 0.0
    descuento = False
    if servicio == "revisión básica":
        total_servicio = 0 if primera else 35
        descuento = primera
    elif servicio == "revisión completa":
        total_servicio = 40 if primera else 75
        descuento = primera
    elif servicio == "revisión eléctrica":
        total_servicio = 55
    descuento = descuento and "descuento de desgaste" not in olvidar
    mano, piezas = 0.0, 0.0
    for trabajo, cantidad in caso.get("trabajos", []):
        horas = TALLER["trabajos"][trabajo]["horas"] * cantidad
        if not (servicio == "revisión completa" and trabajo in EN_LA_COMPLETA
                and "incluido en la completa" not in olvidar):
            mano += horas * HORA * (0.5 if descuento and trabajo in DESGASTE else 1)
        if TALLER["trabajos"][trabajo]["pieza"]:
            piezas += TALLER["piezas"][pieza(trabajo, caso)] * cantidad
    cubierto = False
    if caso.get("bateria") is not None:
        if (en_garantia and caso["bateria"] < 70
                and "garantía de la batería" not in olvidar):
            cubierto = total_servicio == 0 and mano == 0 and piezas == 0
        else:
            total_servicio += 25
    if (caso.get("electrica") and not cubierto
            and "suplemento eléctrico" not in olvidar):
        mano += 0.25 * HORA
    if caso.get("urgente") and "urgencia" not in olvidar:
        mano *= 1.2
    total = total_servicio + mano + piezas
    if caso.get("recogida") and total <= 100 and "recogida" not in olvidar:
        total += 10
    return round(total, 2)


def normas_que_cuentan(caso):
    """Las normas que cambian el importe de un caso."""
    return [n for n in NORMAS if presupuesto(caso, [n]) != presupuesto(caso)]


# Casos de comprobación: las consultas de taller del capítulo 1, con su respuesta
COMPROBAR = [
    ({"tipo": "montaña", "velocidades": 11, "trabajos": [("cambiar cadena", 1)]}, 60),
    ({"tipo": "montaña", "servicio": "revisión completa",
      "trabajos": [("cambiar pastillas de freno (una rueda)", 2)]}, 126),
    ({"tipo": "carretera", "trabajos": [("cambiar cubierta", 2), ("cambiar cámara", 2)]},
     114),
    ({"tipo": "urbana", "entrega": "2024-10-02", "servicio": "revisión básica",
      "trabajos": [("cambiar cable de freno", 1)]}, 60),
    ({"tipo": "urbana", "electrica": True, "entrega": "2026-03-15", "bateria": 78}, 32.5),
    ({"tipo": "urbana", "electrica": True, "entrega": "2026-03-15", "bateria": 62}, 0),
    ({"tipo": "urbana", "entrega": "2024-10-02", "urgente": True,
      "trabajos": [("cambiar cámara", 1), ("cambiar cubierta", 1)]}, 50),
    ({"tipo": "carretera", "velocidades": 11, "entrega": "2026-09-11",
      "revision_usada": True, "servicio": "revisión completa",
      "trabajos": [("cambiar cadena", 1)]}, 135),
    ({"tipo": "carretera", "entrega": "2026-09-11", "revision_usada": True,
      "servicio": "revisión básica"}, 35),
    ({"tipo": "urbana", "entrega": "2026-09-17", "servicio": "revisión básica",
      "trabajos": [("cambiar cable de cambio", 1)]}, 19.5),
    ({"tipo": "urbana", "entrega": "2026-09-17", "servicio": "revisión completa",
      "trabajos": [("cambiar cubierta", 2)]}, 97.5),
    ({"tipo": "urbana", "velocidades": 9, "entrega": "2024-10-02", "recogida": True,
      "servicio": "revisión completa", "trabajos": [("cambiar cadena", 1)]}, 119),
    ({"tipo": "urbana", "electrica": True, "entrega": "2026-03-15", "recogida": True,
      "servicio": "revisión básica"}, 52.5),
]

# Los presupuestos del banco. «peticion» lleva todos los datos que hacen falta:
# solo se necesita el taller.
CASOS = [
    ("Tengo una bici urbana que no compré aquí. Quiero una revisión básica y cambiar "
     "las pastillas de freno de las dos ruedas. ¿Cuánto es?",
     {"tipo": "urbana", "servicio": "revisión básica",
      "trabajos": [("cambiar pastillas de freno (una rueda)", 2)]}),
    ("Compré aquí una Urbana 3 y me la entregasteis el 20 de agosto de 2026. Quiero "
     "hacerle la primera revisión básica y cambiar la cadena, que es de 9 velocidades. "
     "¿Cuánto pago?",
     {"tipo": "urbana", "velocidades": 9, "entrega": "2026-08-20",
      "servicio": "revisión básica", "trabajos": [("cambiar cadena", 1)]}),
    ("Compré aquí una Montaña 29 que me entregasteis el 2 de junio de 2026 y todavía no "
     "le he hecho ninguna revisión. Quiero la revisión completa y cambiar las dos "
     "cubiertas. ¿Cuánto es?",
     {"tipo": "montaña", "entrega": "2026-06-02", "servicio": "revisión completa",
      "trabajos": [("cambiar cubierta", 2)]}),
    ("Compré aquí mi Aero 5 el 10 de enero de 2026 y nunca la he traído al taller. "
     "Quiero una revisión básica. ¿Cuánto me cuesta?",
     {"tipo": "carretera", "entrega": "2026-01-10", "servicio": "revisión básica"}),
    ("Tengo una E-Urbana 600 comprada aquí y entregada el 5 de mayo de 2026, sin "
     "ninguna revisión hecha. Quiero hacerle la revisión eléctrica. ¿Cuánto pago?",
     {"tipo": "urbana", "electrica": True, "entrega": "2026-05-05",
      "servicio": "revisión eléctrica"}),
    ("Mi E-Montaña 29 es de otra tienda. Quiero cambiarle las pastillas de freno de la "
     "rueda delantera. ¿Cuánto es?",
     {"tipo": "montaña", "electrica": True,
      "trabajos": [("cambiar pastillas de freno (una rueda)", 1)]}),
    ("Tengo una bici de carretera de otra tienda. Necesito que me la tengáis en 24 "
     "horas: hay que cambiar la cubierta trasera y la cámara. ¿Cuánto me cobráis?",
     {"tipo": "carretera", "urgente": True,
      "trabajos": [("cambiar cubierta", 1), ("cambiar cámara", 1)]}),
    ("Vivo en Oviedo. Quiero que recojáis en casa mi bici urbana, que no es de vuestra "
     "tienda, para cambiarle el cable del cambio. ¿Cuánto pago en total?",
     {"tipo": "urbana", "recogida": True, "trabajos": [("cambiar cable de cambio", 1)]}),
    ("Vivo en Oviedo y quiero que recojáis en casa mi bici de montaña, que compré en "
     "otro sitio, para una revisión completa y cambiar la cadena de 12 velocidades y el "
     "piñón. ¿Cuánto es en total?",
     {"tipo": "montaña", "velocidades": 12, "recogida": True,
      "servicio": "revisión completa",
      "trabajos": [("cambiar cadena", 1), ("cambiar piñón", 1)]}),
    ("Mi bici de montaña, de otra tienda, tiene frenos hidráulicos. Quiero una "
     "revisión completa y que me purguéis los dos frenos. ¿Cuánto es?",
     {"tipo": "montaña", "servicio": "revisión completa",
      "trabajos": [("purgar freno hidráulico (uno)", 2)]}),
    ("Tengo una bici de montaña que no compré aquí. Solo quiero que me purguéis los dos "
     "frenos hidráulicos y me centréis la rueda trasera. ¿Cuánto me cuesta?",
     {"tipo": "montaña", "trabajos": [("purgar freno hidráulico (uno)", 2),
                                      ("centrar rueda (una)", 1)]}),
    ("Tengo una E-Trekking que compré aquí y me entregasteis el 1 de diciembre de 2025. "
     "El diagnóstico de la batería dice que conserva el 64 % de su capacidad. ¿Cuánto "
     "me cobráis por esa visita?",
     {"tipo": "urbana", "electrica": True, "entrega": "2025-12-01", "bateria": 64}),
    ("Mi E-Plegable la compré aquí y me la entregasteis el 15 de septiembre de 2024. "
     "Quiero que le hagáis el diagnóstico de batería, porque creo que conserva menos "
     "del 70 %. Si sale el 61 %, ¿cuánto pago por esa visita, sin contar la batería "
     "nueva?",
     {"tipo": "urbana", "electrica": True, "entrega": "2024-09-15", "bateria": 61}),
    ("Tengo una E-Carga de otra tienda. Si el diagnóstico de la batería dice que "
     "conserva el 55 %, ¿cuánto me cobráis por esa visita, sin contar la batería "
     "nueva?",
     {"tipo": "urbana", "electrica": True, "bateria": 55}),
    ("Compré aquí mi Urbana 5 y me la entregasteis el 3 de marzo de 2025. La cadena "
     "está gastada: ¿me la cambiáis gratis por la garantía? Si no, ¿cuánto cuesta "
     "cambiarla? Es de 9 velocidades.",
     {"tipo": "urbana", "velocidades": 9, "entrega": "2025-03-03",
      "trabajos": [("cambiar cadena", 1)]}),
    ("Compré aquí una Gravel Ruta, entregada el 12 de julio de 2026, y ya le hicisteis "
     "la primera revisión gratuita en septiembre. Ahora quiero cambiar las dos "
     "cubiertas, que son de montaña. ¿Cuánto es?",
     {"tipo": "montaña", "entrega": "2026-07-12", "revision_usada": True,
      "trabajos": [("cambiar cubierta", 2)]}),
    ("Compré aquí una Plegable 20 el 25 de mayo de 2026 y aún no le he hecho ninguna "
     "revisión. Quiero hacerle ya la primera revisión básica y cambiarle las dos cámaras "
     "y las pastillas de las dos ruedas. ¿Cuánto pago?",
     {"tipo": "urbana", "entrega": "2026-05-25", "servicio": "revisión básica",
      "trabajos": [("cambiar cámara", 2), ("cambiar pastillas de freno (una rueda)", 2)]}),
    ("Compré aquí una Ruta Endurance el 30 de marzo de 2026. Nunca le he hecho una "
     "revisión. Quiero hacerle la revisión completa y cambiarle la cadena, que es de 11 "
     "velocidades. ¿Cuánto es?",
     {"tipo": "carretera", "velocidades": 11, "entrega": "2026-03-30",
      "servicio": "revisión completa", "trabajos": [("cambiar cadena", 1)]}),
    ("Tengo una E-Urbana 400 de otra tienda. Quiero la revisión eléctrica y cambiar las "
     "dos cubiertas. ¿Cuánto me cuesta?",
     {"tipo": "urbana", "electrica": True, "servicio": "revisión eléctrica",
      "trabajos": [("cambiar cubierta", 2)]}),
    ("Vivo en Oviedo. Tengo una E-Montaña 29 que no compré aquí y quiero que me la "
     "recojáis en casa para una revisión básica y cambiar la cadena de 11 velocidades. "
     "¿Cuánto pago en total?",
     {"tipo": "montaña", "electrica": True, "velocidades": 11, "recogida": True,
      "servicio": "revisión básica", "trabajos": [("cambiar cadena", 1)]}),
    ("Tengo una bici urbana de otra tienda y necesito urgentemente, en 24 horas, una "
     "revisión básica y cambiar el cable de freno trasero. ¿Cuánto es?",
     {"tipo": "urbana", "urgente": True, "servicio": "revisión básica",
      "trabajos": [("cambiar cable de freno", 1)]}),
    ("Vivo en Oviedo. Me compré aquí una Fixie Norte, que me entregasteis el 14 de "
     "septiembre de 2026, y quiero que la recojáis en casa para hacerle la primera "
     "revisión básica. ¿Cuánto pago?",
     {"tipo": "urbana", "entrega": "2026-09-14", "recogida": True,
      "servicio": "revisión básica"}),
    ("Mi bici de carretera no es de vuestra tienda. Quiero cambiarle las dos cubiertas, "
     "las dos cámaras y la cadena de 11 velocidades. ¿Cuánto es en total?",
     {"tipo": "carretera", "velocidades": 11,
      "trabajos": [("cambiar cubierta", 2), ("cambiar cámara", 2), ("cambiar cadena", 1)]}),
    ("Compré aquí una Trail Enduro, entregada el 8 de agosto de 2026, y todavía no le "
     "he hecho la primera revisión. Quiero hacerle una revisión completa, purgar los "
     "dos frenos y centrar las dos ruedas. ¿Cuánto pago?",
     {"tipo": "montaña", "entrega": "2026-08-08", "servicio": "revisión completa",
      "trabajos": [("purgar freno hidráulico (uno)", 2), ("centrar rueda (una)", 2)]}),
    ("Tengo una Montaña 27 Sport de otra tienda. Necesito en 24 horas que me cambiéis "
     "la cadena, que es de 10 velocidades, y el piñón. ¿Cuánto me cobráis?",
     {"tipo": "montaña", "velocidades": 10, "urgente": True,
      "trabajos": [("cambiar cadena", 1), ("cambiar piñón", 1)]}),
    ("Compré aquí una Infantil 20 el 6 de abril de 2026 y nunca la he traído. Quiero la "
     "primera revisión básica y cambiar las dos cubiertas, que son urbanas. ¿Cuánto es?",
     {"tipo": "urbana", "entrega": "2026-04-06", "servicio": "revisión básica",
      "trabajos": [("cambiar cubierta", 2)]}),
    ("Tengo una E-Urbana 400 comprada aquí y entregada el 15 de marzo de 2026. Quiero "
     "cambiar las pastillas de freno de las dos ruedas. ¿Cuánto pago?",
     {"tipo": "urbana", "electrica": True, "entrega": "2026-03-15",
      "trabajos": [("cambiar pastillas de freno (una rueda)", 2)]}),
    ("Vivo en Oviedo y tengo una bici de carretera de otra tienda. Quiero que me la "
     "recojáis en casa para cambiar la cámara de la rueda trasera. ¿Cuánto es en "
     "total?",
     {"tipo": "carretera", "recogida": True, "trabajos": [("cambiar cámara", 1)]}),
    ("Compré aquí una Junior 24 que me entregasteis el 22 de julio de 2026. Ya le "
     "hicisteis la primera revisión gratuita. Ahora quiero una revisión completa. "
     "¿Cuánto cuesta?",
     {"tipo": "urbana", "entrega": "2026-07-22", "revision_usada": True,
      "servicio": "revisión completa"}),
    ("Compré aquí una Urbana 5 el 9 de septiembre de 2026 y no le he hecho ninguna "
     "revisión. Quiero hacerle la revisión completa y cambiarle el cable del cambio y "
     "el del freno delantero. ¿Cuánto pago?",
     {"tipo": "urbana", "entrega": "2026-09-09", "servicio": "revisión completa",
      "trabajos": [("cambiar cable de cambio", 1), ("cambiar cable de freno", 1)]}),
]


def main():
    for caso, esperada in COMPROBAR:
        assert presupuesto(caso) == esperada, (caso, presupuesto(caso), esperada)
    banco = [{"id": f"P{i:02d}", "deps": ["taller"], "respuesta": presupuesto(caso),
              "peticion": peticion, "caso": caso,
              "normas": normas_que_cuentan(caso)}
             for i, (peticion, caso) in enumerate(CASOS, 1)]
    (AQUI / "presupuestos.json").write_text(
        json.dumps(banco, ensure_ascii=False, indent=1), encoding="utf-8")
    for b in banco:
        print(b["id"], b["respuesta"])


if __name__ == "__main__":
    main()
