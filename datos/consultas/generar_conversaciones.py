"""Genera conversaciones.json: veinte conversaciones de dos turnos sacadas de las
consultas de dos departamentos de consultas.json. El cliente se presenta y da el
dato clave (su nombre, el pedido, la bicicleta) en el primer turno, a un
departamento, y hace la pregunta con respuesta exacta en el segundo, que es de
otro. La respuesta correcta es la de la consulta original.
Uso: python generar_conversaciones.py
"""
import json
from pathlib import Path

AQUI = Path(__file__).parent

CONVERSACIONES = [
    ("C27", "atencion", "Hola, soy Laura Gómez. ¿Me decís qué día me entregasteis la Urbana 5 del pedido CN-10482?",
     "taller", "Gracias. Quiero hacerle la primera revisión básica y aprovechar para cambiar el cable del cambio. ¿Cuánto pago?"),
    ("C28", "atencion", "Hola, soy Laura Gómez, la de la Urbana 5 del pedido CN-10482. ¿Sigue en garantía?",
     "taller", "Perfecto. En vez de la revisión básica, quiero hacerle ya una revisión completa y cambiar las dos cubiertas. ¿Cuánto pago?"),
    ("C29", "atencion", "Soy Javier Soto. ¿Cómo va mi pedido CN-11302?",
     "ventas", "¿Y qué día os llega reposición de esa bici en mi talla?"),
    ("C30", "atencion", "Soy Óscar Vidal. ¿Qué candado pedí en el pedido CN-11033?",
     "ventas", "Lo quiero cambiar por el Candado Plegable. ¿Cuántos euros más tengo que pagar?"),
    ("C31", "taller", "Soy Lucía Ríos. Os dejo mi Montaña 29 para una revisión completa y para cambiarle las dos cubiertas. ¿Cuánto es?",
     "ventas", "Y ya que estoy, compro el Casco Trail. ¿Cuánto pago en total, con todo?"),
    ("C32", "atencion", "Soy Javier Soto. ¿Qué bici pedí en el pedido CN-11302, y en qué talla?",
     "ventas", "Si cancelo ese pedido y compro en su lugar la Montaña 29 Pro en la misma talla, ¿cuántos euros más tengo que pagar?"),
    ("C33", "atencion", "Soy Sara Molina. Estoy devolviendo el maillot del pedido CN-10990 porque me queda pequeño. ¿Cuándo me devolvéis el dinero?",
     "ventas", "Si pido hoy el mismo maillot en talla L, ¿cuánto me cobráis de envío?"),
    ("C34", "atencion", "Soy Marina Bauzá. ¿Me decís qué compré en el pedido CN-11455?",
     "ventas", "Creo que me cobrasteis mal el envío de ese pedido. ¿Cuánto tendría que haber pagado de envío?"),
    ("C35", "atencion", "Soy Elena Martín. ¿Me confirmáis a qué ciudad me enviáis los pedidos?",
     "ventas", "Quiero el Casco Ciudad en talla L y la Luz Delantera 800, enviados a mi ciudad. ¿Cuánto pago en total con el envío?"),
    ("C36", "atencion", "Soy Marina Bauzá. ¿Tengo algún pedido pendiente con vosotros?",
     "ventas", "Quiero comprar el Candado Plegable y que me lo enviéis a casa. ¿Cuánto pago en total con el envío?"),
    ("C37", "atencion", "Soy Carmen Díez. ¿Hacéis recogidas a domicilio para el taller?",
     "taller", "Quiero que me recojáis en casa la Paseo Clásica para hacerle una revisión completa y cambiarle la cadena, que es de 9 velocidades. ¿Cuánto pago en total?"),
    ("C38", "atencion", "Soy Pablo Fernández. ¿Qué bicicleta os compré?",
     "taller", "Quiero una revisión básica de esa bici y que me la recojáis en casa. ¿Cuánto pago en total?"),
    ("C40", "atencion", "Soy Marta Iglesias. La Aero 3 del pedido CN-11020 me ha quedado grande. ¿Puedo cambiarla todavía?",
     "ventas", "¿Y tenéis existencias en la talla 56? Responde sí solo si puedo cambiarla y además hay existencias."),
    ("C41", "atencion", "Soy Laura Gómez. ¿Está pagado mi pedido CN-11460?",
     "ventas", "Si le añado la Luz Trasera Radar, ¿cuánto pagaré en total por el pedido con el envío?"),
    ("C42", "atencion", "Soy Raúl Ortega. ¿Me podéis enviar los pedidos a casa?",
     "ventas", "Quiero comprar las Alforjas Viaje 40 y el Portabultos Universal y que me los enviéis a casa. ¿Cuánto pago en total con el envío?"),
    ("C43", "atencion", "Soy Ana Prieto. ¿Tenéis bien mi dirección de envío?",
     "ventas", "Quiero el Kit Luces Ciudad enviado a mi casa. ¿Cuánto pago en total con el envío?"),
    ("C44", "atencion", "Soy Javier Soto. ¿Qué ciudad tenéis como mi dirección de envío?",
     "ventas", "Quiero comprar la Montaña 29 Pro y el Casco Trail, enviados a mi ciudad. ¿Cuánto pago en total con el envío?"),
    ("C59", "empresas", "Somos el Ayuntamiento de Siero. ¿Qué tenemos contratado con vosotros?",
     "taller", "Hay que cambiar la cadena, de 9 velocidades, a una de nuestras bicis. ¿Cuánto nos cuesta, con IVA?"),
    ("C60", "empresas", "Somos Mensajería Rápida Astur. ¿Qué bicicletas tenemos con vosotros?",
     "taller", "Una de nuestras E-Carga se ha dado un golpe y hay que centrarle las dos ruedas. ¿Cuánto nos cobráis, sin IVA?"),
    ("C61", "alquiler", "Alquilé una urbana y no contraté el seguro. ¿Qué cubre el seguro, por curiosidad?",
     "taller", "Pues he pinchado: hay que cambiarle la cámara. ¿Cuánto me cobráis por la reparación?"),
]

if __name__ == "__main__":
    origen = {c["id"]: c for c in json.loads((AQUI / "consultas.json").read_text(encoding="utf-8"))}
    salida = [{"id": f"V{i:02d}", "consulta": c, "respuesta": origen[c]["respuesta"],
               "turnos": [{"departamento": d1, "mensaje": m1},
                          {"departamento": d2, "mensaje": m2}]}
              for i, (c, d1, m1, d2, m2) in enumerate(CONVERSACIONES, 1)]
    for s in salida:   # los dos departamentos son los de la consulta original
        assert {t["departamento"] for t in s["turnos"]} == set(origen[s["consulta"]]["deps"]), s["id"]
    (AQUI / "conversaciones.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
    print(len(salida), "conversaciones")
