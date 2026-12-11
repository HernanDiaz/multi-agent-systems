"""Capítulo 6: un enjambre sin modelo de lenguaje. La furgoneta de Ciclos Norte sale de
Oviedo, reparte en quince pueblos de Asturias y vuelve. Comparamos la ruta en el
orden de los pedidos, la del «más cercano primero», muchas hormigas que no se
comunican y una colonia de hormigas que deja feromona. La mejor ruta posible se
calcula con programación dinámica, para saber cuánto falta en cada caso."""
import math
import random
from pathlib import Path

# Latitud y longitud aproximadas. La primera parada es la tienda.
PUEBLOS = {"Oviedo": (43.361, -5.849), "Gijón": (43.545, -5.662),
           "Avilés": (43.555, -5.925), "Mieres": (43.250, -5.767),
           "Langreo": (43.300, -5.683), "Pola de Siero": (43.392, -5.663),
           "Grado": (43.388, -6.073), "Pravia": (43.491, -6.111),
           "Villaviciosa": (43.481, -5.436), "Infiesto": (43.347, -5.365),
           "Cangas de Onís": (43.351, -5.129), "Llanes": (43.420, -4.755),
           "Tineo": (43.337, -6.415), "Luarca": (43.543, -6.536),
           "Pola de Lena": (43.159, -5.829), "Ribadesella": (43.462, -5.059)}
NOMBRES = list(PUEBLOS)          # en el orden en que entraron los pedidos
VUELTAS = 1.3                    # las carreteras no van en línea recta


def kilometros(a, b):
    (la1, lo1), (la2, lo2) = PUEBLOS[a], PUEBLOS[b]
    x = math.radians(lo2 - lo1) * math.cos(math.radians((la1 + la2) / 2))
    y = math.radians(la2 - la1)
    return 6371 * math.hypot(x, y) * VUELTAS


N = len(NOMBRES)
DIST = [[kilometros(a, b) for b in NOMBRES] for a in NOMBRES]


def longitud(ruta):
    """Kilómetros de una ruta que sale de la tienda (0), pasa por todo y vuelve."""
    return sum(DIST[a][b] for a, b in zip(ruta, ruta[1:] + ruta[:1]))


def en_orden_de_pedidos():
    return list(range(N))


def mas_cercano_primero():
    ruta, quedan = [0], set(range(1, N))
    while quedan:
        siguiente = min(quedan, key=lambda j: DIST[ruta[-1]][j])
        ruta.append(siguiente)
        quedan.remove(siguiente)
    return ruta


def paso_de_hormiga(actual, quedan, feromona, azar, alfa=1.0, beta=3.0):
    """Una hormiga elige la siguiente parada al azar, con más probabilidad cuanto más
    cerca esté y cuanta más feromona tenga el camino."""
    pesos = [feromona[actual][j] ** alfa * (1 / DIST[actual][j]) ** beta for j in quedan]
    return azar.choices(quedan, weights=pesos)[0]


def recorrido(feromona, azar):
    ruta, quedan = [0], list(range(1, N))
    while quedan:
        j = paso_de_hormiga(ruta[-1], quedan, feromona, azar)
        ruta.append(j)
        quedan.remove(j)
    return ruta


def hormigas(hormigas_por_ronda=20, rondas=100, evaporacion=0.1, comunicarse=True,
             semilla=0):
    """Colonia de hormigas en la variante MAX-MIN: tras cada ronda, la feromona se
    evapora un poco y solo la mejor ruta encontrada hasta ahora deja la suya, con
    un techo y un suelo para que ningún camino se quede en cero. Con
    comunicarse=False la feromona no cambia nunca: son las mismas hormigas, pero
    cada una busca por su cuenta. Devuelve la mejor ruta y su longitud tras cada
    ronda."""
    azar = random.Random(semilla)
    techo = 1 / (evaporacion * longitud(mas_cercano_primero()))
    feromona = [[techo] * N for _ in range(N)]
    mejor, historia = None, []
    for _ in range(rondas):
        for _ in range(hormigas_por_ronda):
            ruta = recorrido(feromona, azar)
            if mejor is None or longitud(ruta) < longitud(mejor):
                mejor = ruta
        historia.append(longitud(mejor))
        if not comunicarse:
            continue
        techo = 1 / (evaporacion * longitud(mejor))
        suelo = techo / (2 * N)
        for fila in feromona:                      # la feromona se evapora...
            for j in range(N):
                fila[j] *= 1 - evaporacion
        for a, b in zip(mejor, mejor[1:] + mejor[:1]):   # ...y la mejor ruta deja
            feromona[a][b] += 1 / longitud(mejor)         # la suya en sus tramos
            feromona[b][a] += 1 / longitud(mejor)
        for fila in feromona:
            for j in range(N):
                fila[j] = min(techo, max(suelo, fila[j]))
    return mejor, historia


def la_mejor_posible():
    """Programación dinámica de Held y Karp: la ruta más corta exacta. Con 15
    paradas son unos siete millones de pasos; con 30 ya no se podría."""
    paradas = range(1, N)
    coste = {(1 << (j - 1), j): (DIST[0][j], 0) for j in paradas}
    for tamano in range(2, N):
        nuevos = {}
        for (conjunto, ultimo), (c, _) in coste.items():
            if bin(conjunto).count("1") != tamano - 1:
                continue
            for j in paradas:
                bit = 1 << (j - 1)
                if conjunto & bit:
                    continue
                clave = (conjunto | bit, j)
                total = c + DIST[ultimo][j]
                if clave not in nuevos or total < nuevos[clave][0]:
                    nuevos[clave] = (total, ultimo)
        coste.update(nuevos)
    todas = (1 << (N - 1)) - 1
    _, ultimo = min((coste[(todas, j)][0] + DIST[j][0], j) for j in paradas)
    ruta, conjunto = [], todas
    while ultimo:
        ruta.append(ultimo)
        conjunto, ultimo = conjunto & ~(1 << (ultimo - 1)), coste[(conjunto, ultimo)][1]
    return [0] + ruta[::-1]


def main():
    optima = longitud(la_mejor_posible())
    print(f"{'la mejor posible':30s} {optima:6.1f} km")
    for nombre, ruta in [("en el orden de los pedidos", en_orden_de_pedidos()),
                         ("el más cercano primero", mas_cercano_primero())]:
        print(f"{nombre:30s} {longitud(ruta):6.1f} km  (+{longitud(ruta) / optima - 1:.0%})")
    historias = {}
    for comunicarse, nombre in [(False, "2000 hormigas sin feromona"),
                                (True, "colonia: 2000 con feromona")]:
        vueltas = [hormigas(comunicarse=comunicarse, semilla=s) for s in range(10)]
        largos = [longitud(ruta) for ruta, _ in vueltas]
        historias[nombre] = [h for _, h in vueltas]
        media = sum(largos) / len(largos)
        exactas = sum(abs(l - optima) < 0.01 for l in largos)
        print(f"{nombre:30s} {media:6.1f} km  (+{media / optima - 1:.1%}), peor "
              f"{max(largos):.1f}, la mejor posible en {exactas} de 10 semillas")
    return optima, historias


if __name__ == "__main__":
    import json
    optima, historias = main()
    Path("resultados_hormigas.json").write_text(json.dumps(
        {"optima": optima, "ruta_optima": [NOMBRES[i] for i in la_mejor_posible()],
         "mas_cercano": longitud(mas_cercano_primero()),
         "orden_pedidos": longitud(en_orden_de_pedidos()), "historias": historias},
        ensure_ascii=False), encoding="utf-8")
