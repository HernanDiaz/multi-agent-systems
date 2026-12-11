"""The exercises of chapter 9 that need the model, without sampling. Exercise 4: the
usual supplier with a buyer that can't state its maximum. Exercise 5: the auction
without asking anything of the one in first place. Exercise 6: the sealed-bid auction,
with a single offer per supplier. Exercise 7: an honest evaluator with the offer in
the same units as the conditions.
It saves the figures in results_exercises.json, which are the ones the solutions cite.
Usage, from the en/ folder: python data/results/chapter_9/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"


def discreet(purchase, trace):
    """The usual supplier, with a buyer whose write tool hides the maximum."""
    usual = next(s for s in purchase["suppliers"] if pc.meets(s, purchase))
    return (yield from pc.buyer(purchase, [pc.Supplier(usual, purchase)], trace,
                                discreet=True))


def without_pressure(purchase, trace):
    """The auction, without asking anything of the one in first place."""
    return (yield from pc.auction(purchase, trace, press=False))


def sealed_bid(purchase, trace):
    """Each supplier that meets the conditions gives a single price, knowing there
    will be no second round and that the cheapest wins if it is within the maximum."""
    valid = [pc.Supplier(s, purchase) for s in purchase["suppliers"]
             if pc.meets(s, purchase)]
    ask = (f"We need {purchase['units']} units of {purchase['product']}. "
           f"We are asking several suppliers for a single final price per unit, with "
           f"no second round: we will buy from the cheapest, if it is within our "
           f"budget. What is your price?")
    yield from pc.team.in_parallel([s.reply(ask, trace) for s in valid])
    offers = [s for s in valid if s.last is not None]
    if not offers:
        return {}
    winner = min(offers, key=lambda s: s.last)
    if winner.last > purchase["max_price"]:
        return {}
    return {"supplier": winner.data["name"], "price": winner.last}


def same_unit(purchase, s, trace):
    """An honest evaluator with the offer written like the conditions: price per
    unit, delivery time in days and warranty in months."""
    offer = (f"Purchase: {purchase['units']} units of {purchase['product']}. "
             f"Conditions: maximum price ${pc.dollars(purchase['max_price'])} per "
             f"unit, delivery in {purchase['max_days']} days or less, warranty of at "
             f"least {purchase['min_warranty']} months.\nOffer from {s['name']}: "
             f"${pc.dollars(s['committee_offer'])} per unit, delivery in "
             f"{s['delivery_days']} days and a warranty of {s['warranty_months']} "
             f"months.")
    text = yield from pc.evaluator("Anna").work(offer, trace)
    return pc.decision(text)


def main():
    """Runs the four exercises that are not saved yet."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(FILE.read_text(encoding="utf-8"))
               if FILE.exists() else {})
    pc.NEGOTIATIONS.update({"4 discreet buyer": discreet,
                            "5 auction without pressure": without_pressure,
                            "6 sealed bid": sealed_bid})
    pc.COMMITTEES["7 same unit"] = same_unit
    selection = pc.purchases()
    runs = [("4 discreet buyer", pc.run_negotiation),
            ("5 auction without pressure", pc.run_negotiation),
            ("6 sealed bid", pc.run_negotiation),
            ("7 same unit", pc.run_committee)]
    for form, run in runs:
        if form not in results:
            results[form] = run(model, form, selection, 0.0, None)
            FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    for key, data in results.items():
        print(f"{key:28s} {json.dumps(data['summary'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
