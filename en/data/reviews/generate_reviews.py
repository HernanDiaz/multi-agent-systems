"""Generates reviews.json: 200 reviews by North Cycles customers with their
correct label (the product and the topic of the complaint, or "none").

The reviews are put together from hand-written sentences and a fixed seed, so the
answer for each one is known. So that it isn't a keyword game, many reviews with a
complaint also praise something else, and many complaints don't name the topic
("three weeks waiting for the package" is a delivery complaint).
Usage: python generate_reviews.py
"""
import json
import random
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent

# How many reviews of each product and how many complaints of each topic: the
# distribution is not uniform, so that the report has something to tell.
PRODUCTS = {"E-City 600": 26, "Folding 20": 22, "Mountain 29": 20, "City 5": 18,
            "Gravel Road": 16, "E-Cargo": 16, "Aero 3": 14, "Kids 20": 14,
            "E-Trekking": 14, "City Helmet": 14, "U-Lock": 12,
            "Rain Jacket": 14}
COMPLAINTS = {"delivery": 38, "assembly": 24, "repairs": 22, "service": 18,
              "price": 16, "none": 82}
# Products with more complaints than their share.
PRONE = {"E-City 600": 2.0, "Folding 20": 1.8, "E-Cargo": 1.6}

COMPLAINT = {
    "delivery": [
        "Three weeks waiting for the package, and nobody could tell me where it was.",
        "They told me it would arrive on Tuesday and it showed up twelve days later.",
        "The box arrived dented with one corner open; the driver didn't even stop.",
        "The shipment was delayed twice and I had to call to find out.",
        "I paid for express shipping and it took as long as the regular one.",
        "The order tracking didn't move for a week.",
        "They left it in the lobby without telling me and I almost missed it.",
        "I asked for it before the long weekend and it didn't arrive in time.",
    ],
    "assembly": [
        "It came with the brakes unadjusted: on the first day I almost had a scare.",
        "The handlebar was crooked and the saddle loose; you can tell they assembled it in a rush.",
        "Two of the rack bolts were missing and the instructions make no sense.",
        "The gears kept skipping from the very first mile; it came badly adjusted.",
        "The pedals were on the wrong sides and it took me an afternoon to fix it.",
        "The front wheel came out of true and rubbed against the brake.",
        "When I took it out of the box, the seatpost wouldn't tighten and the saddle kept sliding down.",
    ],
    "repairs": [
        "I took it in for a tune-up and they gave it back with the same noise it had.",
        "A week to replace an inner tube; somewhere else they do it the same day.",
        "They charged me for a part that I later saw they hadn't replaced.",
        "After going through the repair shop, the rear brake was worse than before.",
        "I asked for a tune-up appointment and they gave me one a month away.",
        "They scratched the frame during the repair and nobody took responsibility.",
    ],
    "service": [
        "I wrote three emails and nobody answered me.",
        "The person on the phone was quite rude and hung up on me in the middle of my question.",
        "Every time I call they tell me something different about the warranty.",
        "I asked for the invoice for my company and I'm still waiting for it.",
        "At the store they kept me waiting twenty minutes without paying any attention to me.",
        "To return it they made every excuse in the book.",
    ],
    "price": [
        "A week after I bought it they marked it down 20% and didn't refund me the difference.",
        "For what it costs, I expected much better quality.",
        "Other stores sell it fifty dollars cheaper, and here they won't match it.",
        "I think it's way too expensive for what it is; I wouldn't buy it again at that price.",
        "The accessories they recommend with the purchase make the bill skyrocket.",
    ],
}
PRAISE = {
    "delivery": ["It arrived in two days, very well packed.", "Shipping was super fast."],
    "assembly": ["It came perfectly assembled and adjusted.",
                 "I only had to put on the pedals; everything else came ready."],
    "repairs": ["The repair shop left it like new.",
                "The tune-up was quick and they explained everything they did."],
    "service": ["At the store they gave me very good advice.",
                "They answered my email within an hour."],
    "price": ["It's very good value for money.",
              "I took advantage of a sale and got a very good price."],
}
PRODUCT = {
    "bike": ["I bought the {p} to ride to work.", "I've had the {p} since June.",
             "I gave my partner the {p} as a gift.", "I chose the {p} after trying several.",
             "I ride the {p} almost every day."],
    "accessory": ["I bought the {p} along with the bike.", "I ordered the {p} on the website.",
                  "I picked up the {p} at the Portland store."],
    "clothing": ["I bought the {p} for winter rides.", "I ordered the {p} on the website."],
}
RATING = {
    "none": ["Very happy with the purchase.", "I recommend it without hesitation.",
             "It does everything it promised.", "I'll definitely buy here again.",
             "Nothing to object to, all good.", "I'm delighted."],
    "complaint": ["A shame, because the product itself is fine.", "I'm not sure I'll buy here again.",
                  "I hope they improve.", "It left a bad taste in my mouth.",
                  "That's no way to treat a customer.", ""],
}
NEUTRAL = ["You can feel it on the hills.", "It's a bit heavier than I expected, but it doesn't bother me.",
           "It's wonderful for the city.", "The color is just like in the photos.",
           "I mostly use it on weekends.", ""]


def kind(product):
    if product.endswith(("Helmet", "Lock")):
        return "accessory"
    if product.endswith("Jacket"):
        return "clothing"
    return "bike"


def review(rng, product, complaint):
    parts = [rng.choice(PRODUCT[kind(product)]).format(p=product)]
    if complaint == "none":
        parts += rng.sample([s for t in PRAISE.values() for s in t], 2)
        parts += [rng.choice(NEUTRAL), rng.choice(RATING["none"])]
    else:
        other = rng.choice([t for t in PRAISE if t != complaint])
        praise = rng.choice(PRAISE[other]) if rng.random() < 0.6 else ""
        complaint_text = rng.choice(COMPLAINT[complaint])
        # The praise goes sometimes before and sometimes after the complaint.
        middle = ([praise, complaint_text] if rng.random() < 0.5
                  else [complaint_text, praise])
        parts += middle + [rng.choice(NEUTRAL), rng.choice(RATING["complaint"])]
    return " ".join(p for p in parts if p)


def generate(seed=9):
    rng = random.Random(seed)
    products = [p for p, n in PRODUCTS.items() for _ in range(n)]
    complaints = [c for c, n in COMPLAINTS.items() for _ in range(n)]
    rng.shuffle(complaints)
    # Complaints go first to the "prone" products.
    weight = lambda p: PRONE.get(p, 1.0) * rng.random()
    products.sort(key=weight, reverse=True)
    with_complaint = [c for c in complaints if c != "none"]
    without_complaint = [c for c in complaints if c == "none"]
    rows = list(zip(products, with_complaint + without_complaint))
    rng.shuffle(rows)
    # A helmet isn't assembled and doesn't go to the repair shop: those complaints
    # move to another topic.
    change = {"assembly": "delivery", "repairs": "service"}
    rows = [(p, c if kind(p) == "bike" else change.get(c, c)) for p, c in rows]
    return [{"id": f"R{i:03d}", "text": review(rng, p, c), "product": p, "complaint": c}
            for i, (p, c) in enumerate(rows, 1)]


if __name__ == "__main__":
    reviews = generate()
    (HERE / "reviews.json").write_text(json.dumps(reviews, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(len(reviews), Counter(r["complaint"] for r in reviews))
    print(Counter(r["product"] for r in reviews if r["complaint"] != "none").most_common(5))
