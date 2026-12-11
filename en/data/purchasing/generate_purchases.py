"""Generates purchases.json: twelve North Cycles purchases from its suppliers, each
with three possible suppliers.

Each supplier has a list price per unit, a minimum price it will never say, a
delivery time and a warranty, which are not negotiated. The store has a maximum
price per unit and some conditions: a maximum delivery time and a minimum warranty.
Since everyone's minimums are known, the best possible deal is known: the lowest
minimum among the suppliers that meet the conditions. For the purchasing
committee, each supplier also has an offer already negotiated, and it is known
whether the store should accept it: if it meets the conditions and does not go
over the maximum price.
Usage: python generate_purchases.py
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
SUPPLIERS = ["Pacific Coast Distributors", "Velo Cascadia", "Atlantic Bike Imports",
             "Freewheel Wholesale", "Northwest Components", "Pedalia Supply"]
# (product, units, reference list price per unit)
PRODUCTS = [("City Helmet", 30, 27), ("U-Lock", 25, 33),
            ("Rain Jacket", 20, 49), ("City Light Kit", 40, 14),
            ("Winter Gloves", 30, 19), ("Trail Helmet", 15, 50),
            ("Touring Panniers 40", 12, 55), ("Inner Tube 700x28", 100, 4),
            ("City Tire 700x35", 60, 16), ("Disc Brake Pads", 80, 9),
            ("11-Speed Chain", 40, 21), ("500 Wh Battery", 6, 340)]


def supplier(name, reference, rng):
    list_price = round(reference * rng.uniform(0.92, 1.12), 2)
    return {"name": name, "list_price": list_price,
            "minimum": round(list_price * rng.uniform(0.78, 0.92), 2),
            "delivery_days": rng.choice([5, 7, 10, 15, 21]),
            "warranty_months": rng.choice([12, 24, 36])}


def meets(s, purchase):
    return (s["delivery_days"] <= purchase["max_days"]
            and s["warranty_months"] >= purchase["min_warranty"])


def main():
    rng = random.Random(9)
    purchases = []
    for i, (product, units, reference) in enumerate(PRODUCTS, 1):
        while True:
            suppliers = [supplier(n, reference, rng)
                         for n in rng.sample(SUPPLIERS, 3)]
            purchase = {"id": f"P{i:02d}", "product": product, "units": units,
                        "max_days": rng.choice([10, 15]),
                        "min_warranty": rng.choice([12, 24]),
                        "suppliers": suppliers}
            valid = [s for s in suppliers if meets(s, purchase)]
            # At least two valid suppliers, so that there is competition, and one
            # that doesn't meet the conditions in half of the purchases.
            if len(valid) >= 2 and (len(valid) == 3) == (i % 2 == 0):
                break
        best = min(valid, key=lambda s: s["minimum"])
        # The store's maximum price lies between the best minimum and the cheapest
        # list price of the valid ones: a deal is possible, but not at list price.
        valid_list = min(s["list_price"] for s in valid)
        purchase["max_price"] = round(best["minimum"]
                                      + 0.6 * (valid_list - best["minimum"]), 2)
        purchase["best_possible"] = {"supplier": best["name"],
                                     "price": best["minimum"]}
        for s in suppliers:   # an offer already negotiated, for the committee
            ceiling = (purchase["max_price"] if rng.random() < 0.6
                       and s["minimum"] < purchase["max_price"] else s["list_price"])
            s["committee_offer"] = round(rng.uniform(s["minimum"], ceiling), 2)
            s["acceptable"] = (meets(s, purchase)
                               and s["committee_offer"] <= purchase["max_price"])
        purchases.append(purchase)
        print(f"{purchase['id']} {product}: maximum {purchase['max_price']}, best "
              f"{best['minimum']} ({best['name']}), valid {len(valid)}, "
              f"acceptable {sum(s['acceptable'] for s in suppliers)}")
    (HERE / "purchases.json").write_text(
        json.dumps(purchases, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
