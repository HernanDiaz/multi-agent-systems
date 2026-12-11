"""Chapter 6: a swarm without a language model. The North Cycles van leaves the
Portland store, delivers in fifteen towns and comes back. We compare the route in the
order of the orders, the "nearest first" route, many ants that don't communicate and
an ant colony that leaves pheromone. The best possible route is computed with
dynamic programming, to know how far each one falls short."""
import math
import random
from pathlib import Path

# Points on a sketch map of the delivery area. The first stop is the store.
STOPS = {"Portland": (43.361, -5.849), "St. Helens": (43.545, -5.662),
         "Scappoose": (43.555, -5.925), "Oregon City": (43.250, -5.767),
         "Gresham": (43.300, -5.683), "Troutdale": (43.392, -5.663),
         "Hillsboro": (43.388, -6.073), "Forest Grove": (43.491, -6.111),
         "Sandy": (43.481, -5.436), "Estacada": (43.347, -5.365),
         "Government Camp": (43.351, -5.129), "The Dalles": (43.420, -4.755),
         "McMinnville": (43.337, -6.415), "Tillamook": (43.543, -6.536),
         "Canby": (43.159, -5.829), "Hood River": (43.462, -5.059)}
NAMES = list(STOPS)              # in the order in which the orders came in
DETOUR = 1.3                     # roads don't go in a straight line


def miles(a, b):
    """Road miles between two stops: the straight line times the detour."""
    (la1, lo1), (la2, lo2) = STOPS[a], STOPS[b]
    x = math.radians(lo2 - lo1) * math.cos(math.radians((la1 + la2) / 2))
    y = math.radians(la2 - la1)
    return 6371 * math.hypot(x, y) * DETOUR


N = len(NAMES)
DIST = [[miles(a, b) for b in NAMES] for a in NAMES]


def length(route):
    """Miles of a route that leaves the store (0), visits every stop and returns."""
    return sum(DIST[a][b] for a, b in zip(route, route[1:] + route[:1]))


def in_order_of_orders():
    """The route that visits the stops in the order the orders came in."""
    return list(range(N))


def nearest_first():
    """The rule anyone would use: always go to the nearest stop still left."""
    route, left = [0], set(range(1, N))
    while left:
        following = min(left, key=lambda j: DIST[route[-1]][j])
        route.append(following)
        left.remove(following)
    return route


def ant_step(at, left, pheromone, rng, alpha=1.0, beta=3.0):
    """An ant picks the next stop at random, more likely the closer it is and the
    more pheromone the path has."""
    weights = [pheromone[at][j] ** alpha * (1 / DIST[at][j]) ** beta for j in left]
    return rng.choices(left, weights=weights)[0]


def tour(pheromone, rng):
    """A whole route built by one ant, stop by stop."""
    route, left = [0], list(range(1, N))
    while left:
        j = ant_step(route[-1], left, pheromone, rng)
        route.append(j)
        left.remove(j)
    return route


def ants(ants_per_round=20, rounds=100, evaporation=0.1, communicate=True,
         seed=0):
    """Ant colony in the MAX-MIN variant: after each round, the pheromone
    evaporates a little and only the best route found so far leaves its own, with
    a ceiling and a floor so that no path drops to zero. With
    communicate=False the pheromone never changes: they are the same ants, but
    each one searches on its own. Returns the best route and its length after each
    round."""
    rng = random.Random(seed)
    ceiling = 1 / (evaporation * length(nearest_first()))
    pheromone = [[ceiling] * N for _ in range(N)]
    best, history = None, []
    for _ in range(rounds):
        for _ in range(ants_per_round):
            route = tour(pheromone, rng)
            if best is None or length(route) < length(best):
                best = route
        history.append(length(best))
        if not communicate:
            continue
        ceiling = 1 / (evaporation * length(best))
        floor = ceiling / (2 * N)
        for row in pheromone:                      # the pheromone evaporates...
            for j in range(N):
                row[j] *= 1 - evaporation
        for a, b in zip(best, best[1:] + best[:1]):   # ...and the best route leaves
            pheromone[a][b] += 1 / length(best)        # its own on its legs
            pheromone[b][a] += 1 / length(best)
        for row in pheromone:
            for j in range(N):
                row[j] = min(ceiling, max(floor, row[j]))
    return best, history


def best_possible():
    """Held and Karp's dynamic programming: the exact shortest route. With 15
    stops it takes about seven million steps; with 30 it would be out of reach."""
    stops = range(1, N)
    cost = {(1 << (j - 1), j): (DIST[0][j], 0) for j in stops}
    for size in range(2, N):
        new = {}
        for (subset, last), (c, _) in cost.items():
            if bin(subset).count("1") != size - 1:
                continue
            for j in stops:
                bit = 1 << (j - 1)
                if subset & bit:
                    continue
                key = (subset | bit, j)
                total = c + DIST[last][j]
                if key not in new or total < new[key][0]:
                    new[key] = (total, last)
        cost.update(new)
    everything = (1 << (N - 1)) - 1
    _, last = min((cost[(everything, j)][0] + DIST[j][0], j) for j in stops)
    route, subset = [], everything
    while last:
        route.append(last)
        subset, last = subset & ~(1 << (last - 1)), cost[(subset, last)][1]
    return [0] + route[::-1]


def main():
    """The four ways to plan the route, against the best possible one."""
    optimal = length(best_possible())
    print(f"{'the best possible':30s} {optimal:6.1f} miles")
    for name, route in [("in the order of the orders", in_order_of_orders()),
                        ("nearest first", nearest_first())]:
        print(f"{name:30s} {length(route):6.1f} miles  "
              f"(+{length(route) / optimal - 1:.0%})")
    histories = {}
    for communicate, name in [(False, "2000 ants without pheromone"),
                              (True, "colony: 2000 with pheromone")]:
        runs = [ants(communicate=communicate, seed=s) for s in range(10)]
        lengths = [length(route) for route, _ in runs]
        histories[name] = [h for _, h in runs]
        mean = sum(lengths) / len(lengths)
        exact = sum(abs(l - optimal) < 0.01 for l in lengths)
        print(f"{name:30s} {mean:6.1f} miles  (+{mean / optimal - 1:.1%}), worst "
              f"{max(lengths):.1f}, the best possible in {exact} of 10 seeds")
    return optimal, histories


if __name__ == "__main__":
    import json
    optimal, histories = main()
    Path("results_ants.json").write_text(json.dumps(
        {"optimal": optimal, "optimal_route": [NAMES[i] for i in best_possible()],
         "nearest": length(nearest_first()),
         "order_sequence": length(in_order_of_orders()), "histories": histories},
        ensure_ascii=False), encoding="utf-8")
