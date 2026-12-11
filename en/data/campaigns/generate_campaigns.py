"""Generates campaigns.json: eight North Cycles campaign flyers, each with its
rules and with the departments that put offers in it.

Each department puts in one kind of offer. Sales, a bike at a discount. Business,
a fleet of several identical bikes. The repair shop, a bundle of a service and an
accessory, and rentals, a bundle of a day's rental or a ride and an accessory. The
rules are the same in every flyer, with different numbers: the maximum discount,
the minimum units in the warehouse of each product that goes into an offer, and
that no product appears in two offers.

There is no single answer: the chapter's program checks each offer against the
rules. This program only checks that each flyer has a solution, that is, that
there are enough products for nobody to repeat one.
Usage: python generate_campaigns.py
"""
import json
from itertools import permutations
from pathlib import Path

HERE = Path(__file__).parent
SHOP = HERE.parent / "shop"

# (name, dates, maximum discount in %, minimum units, bikes in a fleet,
#  offers from each department, in the order in which they work)
FLYERS = [
    ("Spring on Two Wheels", "March 15–28", 15, 3, 5,
     {"sales": 2, "repair_shop": 2, "rentals": 2}),
    ("Back to School", "September 1–14", 10, 3, 4,
     {"sales": 2, "business": 1, "repair_shop": 1, "rentals": 1}),
    ("Mobility Week", "September 16–22", 20, 4, 5,
     {"business": 2, "sales": 1, "rentals": 2}),
    ("Summer Sale", "July 1–15", 15, 4, 4,
     {"sales": 2, "business": 1, "repair_shop": 2}),
    ("World Bicycle Day", "June 3", 10, 3, 5,
     {"repair_shop": 2, "rentals": 2, "sales": 1}),
    ("Fall Ride", "October 1–31", 15, 5, 5,
     {"rentals": 2, "repair_shop": 1, "business": 2}),
    ("Holidays on Wheels", "December 1–24", 20, 3, 4,
     {"sales": 2, "business": 2, "repair_shop": 1, "rentals": 1}),
    ("Businesses on the Move", "May 1–31", 15, 4, 5,
     {"business": 2, "sales": 2, "repair_shop": 1}),
]


def load(name):
    return json.loads((SHOP / name).read_text(encoding="utf-8"))


def candidates(minimum, fleet):
    """Bikes and accessories that can go into an offer, according to the units."""
    catalog, stock = load("catalog.json"), load("stock.json")
    units = {p["name"]: sum(stock.get(p["ref"], {}).get("units", {}).values())
             for p in catalog}
    bikes = [p["name"] for p in catalog if p["category"].endswith("bikes")
             and units[p["name"]] >= minimum]
    fleets = [b for b in bikes if units[b] >= max(minimum, fleet)]
    accessories = [p["name"] for p in catalog
                   if not p["category"].endswith("bikes")
                   and units[p["name"]] >= minimum]
    return bikes, fleets, accessories


def has_solution(offers, bikes, fleets, accessories):
    """There are different products for all the offers."""
    bundles = offers.get("repair_shop", 0) + offers.get("rentals", 0)
    if bundles > len(accessories):
        return False
    requested = offers.get("business", 0)
    for chosen in permutations(fleets, requested):
        free = [b for b in bikes if b not in chosen]
        if len(free) >= offers.get("sales", 0):
            return True
    return requested == 0 and len(bikes) >= offers.get("sales", 0)


def main():
    flyers = []
    for i, (name, dates, discount, minimum, fleet, offers) in enumerate(FLYERS, 1):
        bikes, fleets, accessories = candidates(minimum, fleet)
        assert has_solution(offers, bikes, fleets, accessories), name
        flyers.append({"id": f"F{i}", "name": name, "dates": dates,
                       "max_discount": discount, "min_units": minimum,
                       "fleet": fleet, "offers": offers,
                       "possible_accessories": len(accessories),
                       "bundles": offers.get("repair_shop", 0)
                       + offers.get("rentals", 0)})
        print(f"F{i} {name}: {sum(offers.values())} offers, "
              f"{flyers[-1]['bundles']} bundles for {len(accessories)} accessories, "
              f"{len(bikes)} bikes ({len(fleets)} for a fleet)")
    (HERE / "campaigns.json").write_text(
        json.dumps(flyers, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
