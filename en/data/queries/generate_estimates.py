"""Generates estimates.json: repair shop estimates with their exact amount.

Each case is described with fields (bike, purchase, service, jobs, rush, pickup,
battery) and the amount is calculated by estimate(), which applies the repair shop
manual. That way the answers don't depend on calculations by hand.
Usage: python generate_estimates.py
"""
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
REPAIR_SHOP = json.loads((HERE.parent / "shop" / "repair_shop.json")
                         .read_text(encoding="utf-8"))
TODAY = date(2026, 10, 8)
RATE = REPAIR_SHOP["hourly_rate"]
WEAR = {"replace inner tube", "replace tire", "replace brake pads (one wheel)",
        "replace chain", "replace shift cable", "replace brake cable",
        "replace cog"}
IN_FULL_TUNE_UP = {"bleed hydraulic brake (one)", "true wheel (one)"}


def months_after(day, months):
    m = day.month - 1 + months
    return date(day.year + m // 12, m % 12 + 1, day.day)


def part(job, case):
    name = REPAIR_SHOP["jobs"][job]["part"]
    if name == "tire":
        return {"city": "city tire", "mountain": "mountain tire",
                "road": "road tire"}[case["type"]]
    if name == "chain":
        return ("11- or 12-speed chain" if case["speeds"] >= 11
                else "9- or 10-speed chain")
    return name


RULES = ["free tune-up", "wear-part discount", "included in the full tune-up",
         "battery warranty", "e-bike surcharge", "rush", "pickup"]


def estimate(case, forget=()):
    """The amount of the visit according to the repair shop manual. With forget,
    the amount that would come out if one of the RULES were not applied: it helps
    to diagnose which rule a wrong answer has skipped."""
    delivered = date.fromisoformat(case["delivered"]) if case.get("delivered") else None
    in_period = delivered is not None and TODAY <= months_after(delivered, 6)
    under_warranty = delivered is not None and TODAY <= months_after(delivered, 24)
    first = (in_period and not case.get("tune_up_used")
             and "free tune-up" not in forget)
    service = case.get("service")
    service_total = 0.0
    discount = False
    if service == "basic tune-up":
        service_total = 0 if first else 35
        discount = first
    elif service == "full tune-up":
        service_total = 40 if first else 75
        discount = first
    elif service == "e-bike tune-up":
        service_total = 55
    discount = discount and "wear-part discount" not in forget
    labor, parts = 0.0, 0.0
    for job, quantity in case.get("jobs", []):
        hours = REPAIR_SHOP["jobs"][job]["hours"] * quantity
        if not (service == "full tune-up" and job in IN_FULL_TUNE_UP
                and "included in the full tune-up" not in forget):
            labor += hours * RATE * (0.5 if discount and job in WEAR else 1)
        if REPAIR_SHOP["jobs"][job]["part"]:
            parts += REPAIR_SHOP["parts"][part(job, case)] * quantity
    covered = False
    if case.get("battery") is not None:
        if (under_warranty and case["battery"] < 70
                and "battery warranty" not in forget):
            covered = service_total == 0 and labor == 0 and parts == 0
        else:
            service_total += 25
    if (case.get("electric") and not covered
            and "e-bike surcharge" not in forget):
        labor += 0.25 * RATE
    if case.get("rush") and "rush" not in forget:
        labor *= 1.2
    total = service_total + labor + parts
    if case.get("pickup") and total <= 100 and "pickup" not in forget:
        total += 10
    return round(total, 2)


def rules_that_count(case):
    """The rules that change the amount of a case."""
    return [r for r in RULES if estimate(case, [r]) != estimate(case)]


# Check cases: the repair shop queries of chapter 1, with their answer
CHECKS = [
    ({"type": "mountain", "speeds": 11, "jobs": [("replace chain", 1)]}, 60),
    ({"type": "mountain", "service": "full tune-up",
      "jobs": [("replace brake pads (one wheel)", 2)]}, 126),
    ({"type": "road", "jobs": [("replace tire", 2), ("replace inner tube", 2)]},
     114),
    ({"type": "city", "delivered": "2024-10-02", "service": "basic tune-up",
      "jobs": [("replace brake cable", 1)]}, 60),
    ({"type": "city", "electric": True, "delivered": "2026-03-15", "battery": 78},
     32.5),
    ({"type": "city", "electric": True, "delivered": "2026-03-15", "battery": 62}, 0),
    ({"type": "city", "delivered": "2024-10-02", "rush": True,
      "jobs": [("replace inner tube", 1), ("replace tire", 1)]}, 50),
    ({"type": "road", "speeds": 11, "delivered": "2026-09-11",
      "tune_up_used": True, "service": "full tune-up",
      "jobs": [("replace chain", 1)]}, 135),
    ({"type": "road", "delivered": "2026-09-11", "tune_up_used": True,
      "service": "basic tune-up"}, 35),
    ({"type": "city", "delivered": "2026-09-17", "service": "basic tune-up",
      "jobs": [("replace shift cable", 1)]}, 19.5),
    ({"type": "city", "delivered": "2026-09-17", "service": "full tune-up",
      "jobs": [("replace tire", 2)]}, 97.5),
    ({"type": "city", "speeds": 9, "delivered": "2024-10-02", "pickup": True,
      "service": "full tune-up", "jobs": [("replace chain", 1)]}, 119),
    ({"type": "city", "electric": True, "delivered": "2026-03-15", "pickup": True,
      "service": "basic tune-up"}, 52.5),
]

# The estimates of the bank. "request" carries all the data needed: only the
# repair shop is needed.
CASES = [
    ("I have a city bike that I didn't buy here. I want a basic tune-up and the "
     "brake pads replaced on both wheels. How much is it?",
     {"type": "city", "service": "basic tune-up",
      "jobs": [("replace brake pads (one wheel)", 2)]}),
    ("I bought a City 3 here and you delivered it to me on August 20, 2026. I want "
     "to do its first basic tune-up and replace the chain, which is 9-speed. How "
     "much do I pay?",
     {"type": "city", "speeds": 9, "delivered": "2026-08-20",
      "service": "basic tune-up", "jobs": [("replace chain", 1)]}),
    ("I bought a Mountain 29 here that you delivered to me on June 2, 2026, and I "
     "haven't had any tune-up done on it yet. I want the full tune-up and both "
     "tires replaced. How much is it?",
     {"type": "mountain", "delivered": "2026-06-02", "service": "full tune-up",
      "jobs": [("replace tire", 2)]}),
    ("I bought my Aero 5 here on January 10, 2026, and I've never brought it to the "
     "repair shop. I want a basic tune-up. How much does it cost me?",
     {"type": "road", "delivered": "2026-01-10", "service": "basic tune-up"}),
    ("I have an E-City 600 bought here and delivered on May 5, 2026, with no "
     "tune-up done yet. I want to give it the e-bike tune-up. How much do I pay?",
     {"type": "city", "electric": True, "delivered": "2026-05-05",
      "service": "e-bike tune-up"}),
    ("My E-Mountain 29 is from another store. I want the brake pads on the front "
     "wheel replaced. How much is it?",
     {"type": "mountain", "electric": True,
      "jobs": [("replace brake pads (one wheel)", 1)]}),
    ("I have a road bike from another store. I need it back within 24 hours: the "
     "rear tire and the inner tube need replacing. How much do you charge me?",
     {"type": "road", "rush": True,
      "jobs": [("replace tire", 1), ("replace inner tube", 1)]}),
    ("I live in Portland. I want you to pick up my city bike at my home, which "
     "isn't from your store, to replace the shift cable. How much do I pay in "
     "total?",
     {"type": "city", "pickup": True, "jobs": [("replace shift cable", 1)]}),
    ("I live in Portland and I want you to pick up my mountain bike at my home, "
     "which I bought somewhere else, for a full tune-up and to replace the 12-speed "
     "chain and the cog. How much is it in total?",
     {"type": "mountain", "speeds": 12, "pickup": True,
      "service": "full tune-up",
      "jobs": [("replace chain", 1), ("replace cog", 1)]}),
    ("My mountain bike, from another store, has hydraulic brakes. I want a full "
     "tune-up and both brakes bled. How much is it?",
     {"type": "mountain", "service": "full tune-up",
      "jobs": [("bleed hydraulic brake (one)", 2)]}),
    ("I have a mountain bike that I didn't buy here. I just want both hydraulic "
     "brakes bled and the rear wheel trued. How much does it cost me?",
     {"type": "mountain", "jobs": [("bleed hydraulic brake (one)", 2),
                                   ("true wheel (one)", 1)]}),
    ("I have an E-Trekking that I bought here and you delivered to me on December "
     "1, 2025. The battery check says it keeps 64% of its capacity. How much do you "
     "charge me for that visit?",
     {"type": "city", "electric": True, "delivered": "2025-12-01", "battery": 64}),
    ("I bought my E-Folding here and you delivered it to me on September 15, 2024. "
     "I want you to do the battery check, because I think it keeps less than 70%. "
     "If it comes out at 61%, how much do I pay for that visit, not counting the "
     "new battery?",
     {"type": "city", "electric": True, "delivered": "2024-09-15", "battery": 61}),
    ("I have an E-Cargo from another store. If the battery check says it keeps 55%, "
     "how much do you charge me for that visit, not counting the new battery?",
     {"type": "city", "electric": True, "battery": 55}),
    ("I bought my City 5 here and you delivered it to me on March 3, 2025. The "
     "chain is worn: will you replace it for free under the warranty? If not, how "
     "much does it cost to replace it? It's 9-speed.",
     {"type": "city", "speeds": 9, "delivered": "2025-03-03",
      "jobs": [("replace chain", 1)]}),
    ("I bought a Gravel Road here, delivered on July 12, 2026, and you already did "
     "its free first tune-up in September. Now I want to replace both tires, which "
     "are mountain tires. How much is it?",
     {"type": "mountain", "delivered": "2026-07-12", "tune_up_used": True,
      "jobs": [("replace tire", 2)]}),
    ("I bought a Folding 20 here on May 25, 2026, and I haven't had any tune-up "
     "done on it yet. I want to do its first basic tune-up now and replace both "
     "inner tubes and the pads on both wheels. How much do I pay?",
     {"type": "city", "delivered": "2026-05-25", "service": "basic tune-up",
      "jobs": [("replace inner tube", 2), ("replace brake pads (one wheel)", 2)]}),
    ("I bought a Road Endurance here on March 30, 2026. I've never had a tune-up "
     "done on it. I want to give it the full tune-up and replace the chain, which "
     "is 11-speed. How much is it?",
     {"type": "road", "speeds": 11, "delivered": "2026-03-30",
      "service": "full tune-up", "jobs": [("replace chain", 1)]}),
    ("I have an E-City 400 from another store. I want the e-bike tune-up and both "
     "tires replaced. How much does it cost me?",
     {"type": "city", "electric": True, "service": "e-bike tune-up",
      "jobs": [("replace tire", 2)]}),
    ("I live in Portland. I have an E-Mountain 29 that I didn't buy here, and I "
     "want you to pick it up at my home for a basic tune-up and to replace the "
     "11-speed chain. How much do I pay in total?",
     {"type": "mountain", "electric": True, "speeds": 11, "pickup": True,
      "service": "basic tune-up", "jobs": [("replace chain", 1)]}),
    ("I have a city bike from another store and I urgently need, within 24 hours, "
     "a basic tune-up and the rear brake cable replaced. How much is it?",
     {"type": "city", "rush": True, "service": "basic tune-up",
      "jobs": [("replace brake cable", 1)]}),
    ("I live in Portland. I bought a North Fixie here, which you delivered to me on "
     "September 14, 2026, and I want you to pick it up at my home for its first "
     "basic tune-up. How much do I pay?",
     {"type": "city", "delivered": "2026-09-14", "pickup": True,
      "service": "basic tune-up"}),
    ("My road bike isn't from your store. I want to replace both tires, both inner "
     "tubes and the 11-speed chain. How much is it in total?",
     {"type": "road", "speeds": 11,
      "jobs": [("replace tire", 2), ("replace inner tube", 2),
               ("replace chain", 1)]}),
    ("I bought a Trail Enduro here, delivered on August 8, 2026, and I haven't done "
     "its first tune-up yet. I want to give it a full tune-up, bleed both brakes "
     "and true both wheels. How much do I pay?",
     {"type": "mountain", "delivered": "2026-08-08", "service": "full tune-up",
      "jobs": [("bleed hydraulic brake (one)", 2), ("true wheel (one)", 2)]}),
    ("I have a Mountain 27 Sport from another store. I need you to replace the "
     "chain, which is 10-speed, and the cog within 24 hours. How much do you "
     "charge me?",
     {"type": "mountain", "speeds": 10, "rush": True,
      "jobs": [("replace chain", 1), ("replace cog", 1)]}),
    ("I bought a Kids 20 here on April 6, 2026, and I've never brought it in. I "
     "want the first basic tune-up and both tires replaced, which are city tires. "
     "How much is it?",
     {"type": "city", "delivered": "2026-04-06", "service": "basic tune-up",
      "jobs": [("replace tire", 2)]}),
    ("I have an E-City 400 bought here and delivered on March 15, 2026. I want the "
     "brake pads replaced on both wheels. How much do I pay?",
     {"type": "city", "electric": True, "delivered": "2026-03-15",
      "jobs": [("replace brake pads (one wheel)", 2)]}),
    ("I live in Portland and I have a road bike from another store. I want you to "
     "pick it up at my home to replace the inner tube of the rear wheel. How much "
     "is it in total?",
     {"type": "road", "pickup": True, "jobs": [("replace inner tube", 1)]}),
    ("I bought a Junior 24 here that you delivered to me on July 22, 2026. You "
     "already did its free first tune-up. Now I want a full tune-up. How much does "
     "it cost?",
     {"type": "city", "delivered": "2026-07-22", "tune_up_used": True,
      "service": "full tune-up"}),
    ("I bought a City 5 here on September 9, 2026, and I haven't had any tune-up "
     "done on it. I want to give it the full tune-up and replace the shift cable "
     "and the front brake cable. How much do I pay?",
     {"type": "city", "delivered": "2026-09-09", "service": "full tune-up",
      "jobs": [("replace shift cable", 1), ("replace brake cable", 1)]}),
]


def main():
    for case, expected in CHECKS:
        assert estimate(case) == expected, (case, estimate(case), expected)
    bank = [{"id": f"P{i:02d}", "departments": ["repair_shop"],
             "answer": estimate(case), "request": request, "case": case,
             "rules": rules_that_count(case)}
            for i, (request, case) in enumerate(CASES, 1)]
    (HERE / "estimates.json").write_text(
        json.dumps(bank, ensure_ascii=False, indent=1), encoding="utf-8")
    for b in bank:
        print(b["id"], b["answer"])


if __name__ == "__main__":
    main()
