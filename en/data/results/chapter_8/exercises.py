"""The exercises of chapter 8 that need the model, without sampling and with the first
four flyers. Exercise 4: the blackboard with what's free, with the price and the units
of each free product. Exercise 5: the blackboard in parallel with 30 steps per agent
instead of 20. Exercise 6: by messages, but passing on only the offers already
registered. Saves the figures in results_exercises.json, which are the ones the
solutions cite.
Usage, from the en/ folder: python data/results/chapter_8/exercises.py"""
import collections
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"
STEPS = {"4 what's free with stock": 20, "5 thirty steps": 30, "6 offers only": 20}


class WithStock(pc.Flyer):
    """The blackboard with what's free, but each free product comes with its
    reference, its price and the units in the warehouse, adding up all sizes."""

    def unused(self):
        """The free products, each with its reference, price and units."""
        free = set(super().unused())
        listing = []
        for ref, product in pc.shop.CATALOG.items():
            if product["name"] in free:
                warehouse = pc.shop.STOCK.get(ref)
                units = sum(warehouse["units"].values()) if warehouse else 0
                listing.append(f"{product['name']} ({ref}, ${product['price']}, "
                               f"{units} units)")
        return listing


def with_stock(flyer, trace):
    """The blackboard with what's free, with stock in the list."""
    record = WithStock(reserve=True, free=True)
    jobs = [pc.department(d, flyer, record, blackboard=True)
            .work(pc.task(flyer, d), trace) for d in flyer["offers"]]
    yield from pc.team.in_parallel(jobs)
    return record


def thirty_steps(flyer, trace):
    """The blackboard in parallel, with 30 steps per agent."""
    record = pc.Flyer(reserve=True)
    agents = {d: pc.department(d, flyer, record, blackboard=True)
              for d in flyer["offers"]}
    for agent in agents.values():
        agent.max_steps = 30
    yield from pc.team.in_parallel([a.work(pc.task(flyer, d), trace)
                                    for d, a in agents.items()])
    return record


def offers_only(flyer, trace):
    """One after another, and each one gets only the list of registered offers."""
    record = pc.Flyer()
    for d in flyer["offers"]:
        text = pc.task(flyer, d, at_once=False)
        if record.offers:
            text += ("\n\nOffers that other departments have already registered:\n"
                     + "\n".join(f"- {o['department']}: {o['products']} "
                                 f"(${o['campaign_price']})" for o in record.offers))
        yield from pc.department(d, flyer, record).work(text, trace)
    return record


def out_of_steps(rows, steps):
    """The agents that used up all their steps."""
    total = 0
    for row in rows:
        responses = collections.Counter(t["agent"] for t in row["trace"]
                                        if t["type"] == "response")
        total += sum(n >= steps for n in responses.values())
    return total


def main():
    """Runs each exercise not yet saved and prints the figures of all of them."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(FILE.read_text(encoding="utf-8"))
               if FILE.exists() else {})
    pc.FORMS.update({"4 what's free with stock": with_stock,
                     "5 thirty steps": thirty_steps,
                     "6 offers only": offers_only})
    selection = pc.flyers()[:4]
    for form, steps in STEPS.items():
        if form not in results:
            rows, seconds = pc.run_all(model, form, selection)
            results[form] = {"summary": {**pc.summary(rows, seconds),
                                         "out_of_steps": out_of_steps(rows, steps)},
                             "rows": rows}
            FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    for key, data in results.items():
        print(f"{key:28s} {json.dumps(data['summary'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
