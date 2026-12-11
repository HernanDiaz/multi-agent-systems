"""Genera resenas.json: 200 reseñas de clientes de Ciclos Norte con su etiqueta
correcta (el producto y el tema de la queja, o «ninguna»).

Las reseñas se montan con frases escritas a mano y una semilla fija, así que se
conoce la respuesta de cada una. Para que no sea un juego de palabras clave, muchas
reseñas con queja elogian también otra cosa, y muchas quejas no nombran el tema
(«tres semanas esperando el paquete» es una queja de entrega).
Uso: python generar_resenas.py
"""
import json
import random
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).parent

# Cuántas reseñas de cada producto y cuántas quejas de cada tema: el reparto no es
# uniforme, para que el informe tenga algo que contar.
PRODUCTOS = {"E-Urbana 600": 26, "Plegable 20": 22, "Montaña 29": 20, "Urbana 5": 18,
             "Gravel Ruta": 16, "E-Carga": 16, "Aero 3": 14, "Infantil 20": 14,
             "E-Trekking": 14, "Casco Ciudad": 14, "Candado en U": 12,
             "Chaqueta Lluvia": 14}
QUEJAS = {"entrega": 38, "montaje": 24, "taller": 22, "atencion": 18, "precio": 16,
          "ninguna": 82}
# Productos con más quejas de las que les tocarían.
PROPENSOS = {"E-Urbana 600": 2.0, "Plegable 20": 1.8, "E-Carga": 1.6}

QUEJA = {
    "entrega": [
        "Tres semanas esperando el paquete, y nadie sabía decirme dónde estaba.",
        "Me dijeron que llegaba el martes y apareció doce días después.",
        "La caja llegó abollada y con una esquina abierta; el repartidor ni se paró.",
        "El envío se retrasó dos veces y tuve que llamar yo para enterarme.",
        "Pagué el envío urgente y tardó lo mismo que el normal.",
        "El seguimiento del pedido estuvo una semana sin moverse.",
        "Lo dejaron en el portal sin avisar y casi me lo quedo sin ver.",
        "Pedí que me lo trajeran antes del puente y no llegó a tiempo.",
    ],
    "montaje": [
        "Vino con los frenos sin ajustar: el primer día casi me doy un susto.",
        "El manillar estaba torcido y el sillín flojo, se nota que la montaron con prisa.",
        "Faltaban dos tornillos del portabultos y las instrucciones no se entienden.",
        "El cambio saltaba de piñón desde el primer kilómetro; venía mal regulado.",
        "Los pedales estaban cruzados de lado y me costó una tarde arreglarlo.",
        "La rueda delantera venía descentrada y rozaba con la zapata.",
        "Al sacarla de la caja, la tija no apretaba y el sillín se iba bajando.",
    ],
    "taller": [
        "La llevé a la revisión y me la devolvieron con el mismo ruido que tenía.",
        "Una semana para cambiar una cámara; en otro sitio me lo hacen en el día.",
        "Me cobraron una pieza que luego vi que no habían cambiado.",
        "Tras pasar por el taller, el freno trasero quedó peor que antes.",
        "Pedí cita para la revisión y me la dieron para dentro de un mes.",
        "En la reparación me rayaron el cuadro y nadie se hizo cargo.",
    ],
    "atencion": [
        "Escribí tres correos y nadie me contestó.",
        "La persona del teléfono fue bastante borde y me colgó a mitad de la consulta.",
        "Cada vez que llamo me cuentan una cosa distinta sobre la garantía.",
        "Pedí la factura para la empresa y todavía la estoy esperando.",
        "En la tienda me tuvieron veinte minutos esperando sin hacerme caso.",
        "Para devolverlo me pusieron todas las pegas del mundo.",
    ],
    "precio": [
        "A la semana de comprarlo lo pusieron un 20 % más barato y no me devolvieron la diferencia.",
        "Por lo que cuesta, esperaba bastante más calidad.",
        "En otras tiendas está cincuenta euros más barato, y aquí no lo igualan.",
        "Me parece carísimo para lo que es; no lo volvería a comprar a ese precio.",
        "Los accesorios que te recomiendan con la compra disparan la cuenta.",
    ],
}
ELOGIO = {
    "entrega": ["Llegó en dos días, muy bien embalada.", "El envío fue rapidísimo."],
    "montaje": ["Vino perfectamente montada y ajustada.",
                "Solo tuve que poner los pedales; todo lo demás venía listo."],
    "taller": ["En el taller me la dejaron como nueva.",
               "La revisión fue rápida y me explicaron todo lo que hicieron."],
    "atencion": ["En la tienda me aconsejaron muy bien.",
                 "Me contestaron el correo en una hora."],
    "precio": ["Tiene muy buena relación calidad-precio.",
               "Aproveché una oferta y salió muy bien de precio."],
}
PRODUCTO = {
    "bicicleta": ["Compré la {p} para ir al trabajo.", "Tengo la {p} desde junio.",
                  "Le regalé a mi pareja la {p}.", "Me decidí por la {p} después de probar varias.",
                  "Uso la {p} casi todos los días."],
    "accesorio": ["Compré el {p} junto con la bici.", "Pedí el {p} por la web.",
                  "Me llevé el {p} en la tienda de Oviedo."],
    "prenda": ["Compré la {p} para las salidas de invierno.", "Pedí la {p} por la web."],
}
VALORACION = {
    "ninguna": ["Muy contento con la compra.", "La recomiendo sin dudarlo.",
                "Cumple todo lo que prometía.", "Repetiré seguro.",
                "Nada que objetar, todo correcto.", "Estoy encantado."],
    "queja": ["Una pena, porque el producto en sí está bien.", "No sé si repetiré.",
              "Espero que lo mejoren.", "Me ha dejado mal sabor de boca.",
              "Así no se trata a un cliente.", ""],
}
NEUTRAS = ["Se nota en las cuestas.", "Pesa algo más de lo que pensaba, pero no me molesta.",
           "Para la ciudad va de maravilla.", "El color es igual que en las fotos.",
           "La uso sobre todo los fines de semana.", ""]


def clase(producto):
    if producto.startswith(("Casco", "Candado")):
        return "accesorio"
    if producto.startswith("Chaqueta"):
        return "prenda"
    return "bicicleta"


def resena(azar, producto, queja):
    partes = [azar.choice(PRODUCTO[clase(producto)]).format(p=producto)]
    if queja == "ninguna":
        partes += azar.sample([f for t in ELOGIO.values() for f in t], 2)
        partes += [azar.choice(NEUTRAS), azar.choice(VALORACION["ninguna"])]
    else:
        otro = azar.choice([t for t in ELOGIO if t != queja])
        elogio = azar.choice(ELOGIO[otro]) if azar.random() < 0.6 else ""
        queja_txt = azar.choice(QUEJA[queja])
        # El elogio va unas veces antes y otras después de la queja.
        medio = [elogio, queja_txt] if azar.random() < 0.5 else [queja_txt, elogio]
        partes += medio + [azar.choice(NEUTRAS), azar.choice(VALORACION["queja"])]
    return " ".join(p for p in partes if p)


def generar(semilla=9):
    azar = random.Random(semilla)
    productos = [p for p, n in PRODUCTOS.items() for _ in range(n)]
    quejas = [q for q, n in QUEJAS.items() for _ in range(n)]
    azar.shuffle(quejas)
    # Las quejas se reparten antes entre los productos «propensos».
    peso = lambda p: PROPENSOS.get(p, 1.0) * azar.random()
    productos.sort(key=peso, reverse=True)
    con_queja = [q for q in quejas if q != "ninguna"]
    sin_queja = [q for q in quejas if q == "ninguna"]
    filas = list(zip(productos, con_queja + sin_queja))
    azar.shuffle(filas)
    # Un casco no se monta ni pasa por el taller: esas quejas pasan a otro tema.
    cambio = {"montaje": "entrega", "taller": "atencion"}
    filas = [(p, q if clase(p) == "bicicleta" else cambio.get(q, q)) for p, q in filas]
    return [{"id": f"R{i:03d}", "texto": resena(azar, p, q), "producto": p, "queja": q}
            for i, (p, q) in enumerate(filas, 1)]


if __name__ == "__main__":
    resenas = generar()
    (AQUI / "resenas.json").write_text(json.dumps(resenas, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(len(resenas), Counter(r["queja"] for r in resenas))
    print(Counter(r["producto"] for r in resenas if r["queja"] != "ninguna").most_common(5))
