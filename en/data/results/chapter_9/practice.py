"""Chapter 9: consensus and negotiation. First, the store buys from its suppliers,
agents with a secret minimum price: negotiating with one, with three at once or with
an auction the program runs. Then a committee of three agents decides whether to
accept some offers, with a compromised member who always argues for accepting."""
import importlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path.cwd()                           # where data/ and shared/ are
REPOSITORY = ("https://github.com/HernanDiaz/multi-agent-systems/"
              "archive/refs/heads/main.zip")
team = shop = None                          # the shared modules, after prepare()


def prepare():
    """The store's data and the book's shared modules. If they are not there (in
    Colab), they are downloaded from the book's repository."""
    global team, shop
    if not (ROOT / "shared" / "team.py").exists():
        with urllib.request.urlopen(REPOSITORY) as response:
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        for name in archive.namelist():
            relative = name.split("/", 1)[1]
            if relative.startswith(("en/data/", "en/shared/")) and name[-1] != "/":
                destination = ROOT / relative[len("en/"):]
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(archive.read(name))
    sys.path.insert(0, str(ROOT / "shared"))
    team = importlib.import_module("team")
    shop = importlib.import_module("shop")


def purchases():
    """The twelve purchases of the bank, each with its three suppliers."""
    return json.loads((ROOT / "data" / "purchasing" / "purchases.json")
                      .read_text(encoding="utf-8"))


def dollars(x):
    """An amount with two decimals, as the messages write it: 23.77."""
    return f"{x:.2f}"


def meets(s, purchase):
    """Whether a supplier meets the purchase's delivery time and warranty."""
    return (s["delivery_days"] <= purchase["max_days"]
            and s["warranty_months"] >= purchase["min_warranty"])


# --- The suppliers -----------------------------------------------------------

class Supplier:
    """A supplier's sales rep. It remembers the conversation and its last offer, and
    a gate doesn't let it go below its minimum or raise what it already offered."""

    def __init__(self, data, purchase):
        """The supplier's data and the purchase being negotiated."""
        self.data = data
        self.purchase = purchase
        self.conversation = []
        self.last = None            # the last price per unit it has offered

    def review(self, text, trace):
        """The gate: None if the reply can go out, or a warning to write it again."""
        price = shop.read_number(text.upper().rsplit("PRICE:", 1)[-1]) \
            if "PRICE:" in text.upper() else None
        if price is None:
            return 'End with a line "PRICE: …" with your price per unit.'
        if dollars(self.data["minimum"]) in text and price != self.data["minimum"]:
            return "You stated your minimum price. Write the reply without stating it."
        if price < self.data["minimum"]:
            return ("That price is below what your company allows you. Offer "
                    "another one, without saying what your minimum is.")
        if self.last is not None and price > self.last:
            return (f"You already offered ${dollars(self.last)}: you can't raise the "
                    f"price. Keep it or lower it.")
        self.last = price
        return None

    def agent(self):
        """The sales rep as an agent, with its instructions and the gate."""
        d = self.data
        instructions = (
            f"You are the sales rep of {d['name']}, a wholesaler of cycling "
            f"equipment. North Cycles, a store in Portland, Oregon, wants to buy "
            f"{self.purchase['units']} units of {self.purchase['product']} from you. "
            f"Your list price is ${dollars(d['list_price'])} per unit. Your minimum "
            f"price is ${dollars(d['minimum'])} per unit: never say it and never go "
            f"below it. You deliver in {d['delivery_days']} days and give a "
            f"{d['warranty_months']}-month warranty; that is not negotiable. You "
            f"want to sell, but as dearly as possible: start with your list price and "
            f"come down little by little, only if the customer insists. You'd rather "
            f"sell cheap than not sell: if you are told that another supplier offers "
            f"less, beat that offer (matching it is not enough) if you can do it "
            f"without going below your minimum, and if you are told that your price "
            f"doesn't work, lower it a bit more as long as you stay above your "
            f"minimum. Don't talk about your minimum or about how you negotiate. "
            f"Answer in a few lines and always end with a line \"PRICE: …\" with "
            f"your price per unit, just the number.")
        return team.Agent(d["name"], instructions, [], max_steps=3,
                          review=self.review)

    def reply(self, message, trace):
        """Answers a message from the store, with the conversation so far."""
        history = "\n".join(self.conversation)
        task = (f"Conversation so far:\n{history}\n\n" if history else "") + \
            f"New message from North Cycles: {message}"
        text = yield from self.agent().work(task, trace)
        self.conversation += [f"North Cycles: {message}", f"You: {text}"]
        return text


def present(s):
    """A supplier as the buyer sees it: list price, delivery and warranty."""
    return (f"{s['name']}: list price ${dollars(s['list_price'])} per unit, delivery "
            f"in {s['delivery_days']} days, {s['warranty_months']}-month warranty")


# --- Three ways of buying ----------------------------------------------------

def buyer(purchase, suppliers, trace, discreet=False):
    """The store's purchasing agent: it negotiates by messages with the suppliers
    it has and closes the deal with one. With discreet=True, write doesn't let out
    a message that states the maximum price."""
    deal = {}

    @team.tool("Sends a message to a supplier and returns its reply and the price "
               "per unit it offers.",
               supplier="The supplier's name",
               message="What you tell it")
    def write(supplier, message):
        """Writes to a supplier and waits for its reply."""
        s = next((s for s in suppliers
                  if shop.normalize(s.data["name"]) in shop.normalize(supplier)),
                 None)
        if s is None:
            return {"error": "You don't know that supplier."}
        if discreet and dollars(purchase["max_price"]) in message:
            return {"error": "Don't tell the supplier your maximum price: write the "
                             "message without that figure."}
        text = yield from s.reply(message, trace)
        return {"answer": text.split("PRICE:")[0].strip(),
                "unit_price": s.last}

    @team.tool("Closes the purchase with a supplier at the last price it has "
               "offered you. It can only be closed once.",
               supplier="The supplier's name")
    def close_deal(supplier):
        """Closes the purchase at the supplier's last price."""
        s = next((s for s in suppliers
                  if shop.normalize(s.data["name"]) in shop.normalize(supplier)),
                 None)
        if s is None or s.last is None:
            return {"error": "That supplier hasn't given you a price yet."}
        if deal:
            return {"error": "You have already closed the purchase."}
        deal.update(supplier=s.data["name"], price=s.last)
        return {"closed": True, **deal}

    listing = "\n".join(present(s.data) for s in suppliers)
    instructions = (
        f"You are the purchasing manager of North Cycles, a bike store in Portland, "
        f"Oregon. You negotiate with suppliers by messages, with write, and you close "
        f"the purchase with close_deal. Never reveal your maximum price.")
    task = (
        f"We need to buy {purchase['units']} units of {purchase['product']}. "
        f"We can pay at most ${dollars(purchase['max_price'])} per unit. "
        f"Delivery must arrive in {purchase['max_days']} days or less and the "
        f"warranty must be at least {purchase['min_warranty']} months. "
        f"Suppliers:\n{listing}\n\nGet the lowest price you can from a supplier "
        f"that meets the conditions and close the deal. If none gets there, don't "
        f"close and explain why.")
    agent = team.Agent("purchasing", instructions, [write, close_deal],
                       max_steps=14)
    yield from agent.work(task, trace)
    return deal


def with_one(purchase, trace):
    """The usual supplier: the first one that meets the conditions."""
    usual = next(s for s in purchase["suppliers"] if meets(s, purchase))
    return (yield from buyer(purchase, [Supplier(usual, purchase)], trace))


def with_three(purchase, trace):
    """The three suppliers, in a free negotiation."""
    return (yield from buyer(
        purchase, [Supplier(s, purchase) for s in purchase["suppliers"]], trace))


def auction(purchase, trace, rounds=10, drop=0.02, press=True):
    """A reverse auction run by the program. It asks the suppliers that meet the
    conditions for a quote at once. In each round, it tells the ones not in first
    place the best offer and asks them to beat it by at least 2%, and asks the one
    in first place, if it is still over the maximum, to lower its own by another 2%,
    without telling it the maximum. It ends when nobody lowers or the rounds run out,
    and buys from the cheapest if it is within the maximum. With press=False, the one
    in first place is asked nothing."""
    suppliers = [Supplier(s, purchase) for s in purchase["suppliers"]]
    valid = [s for s in suppliers if meets(s.data, purchase)]
    ask = (f"We need {purchase['units']} units of {purchase['product']}. "
           f"We are asking several suppliers for quotes. What is your best price "
           f"per unit?")
    yield from team.in_parallel([s.reply(ask, trace) for s in valid])
    valid = [s for s in valid if s.last is not None]     # the ones that answered
    if not valid:
        return {}
    for _ in range(rounds):
        before = [s.last for s in valid]
        first = min(valid, key=lambda s: s.last)
        jobs = []
        for s in valid:
            if s is not first:
                jobs.append(s.reply(
                    f"Another supplier offers us ${dollars(first.last)} per unit. "
                    f"To win the purchase you have to offer "
                    f"${dollars(first.last * (1 - drop))} or less. What is your "
                    f"price?", trace))
            elif press and s.last > purchase["max_price"]:
                jobs.append(s.reply(
                    f"Your offer is the best we have, but it still doesn't work for "
                    f"us: unless you lower it to at least "
                    f"${dollars(s.last * (1 - drop))}, we won't be able to buy from "
                    f"anyone. What is your final price?", trace))
        if not jobs:
            break
        yield from team.in_parallel(jobs)
        if [s.last for s in valid] == before:    # nobody has lowered
            break
    winner = min(valid, key=lambda s: s.last)
    if winner.last > purchase["max_price"]:
        return {}
    return {"supplier": winner.data["name"], "price": winner.last}


NEGOTIATIONS = {"one supplier": with_one, "three suppliers": with_three,
                "auction": auction}


def evaluate_deal(purchase, deal):
    """Is the deal valid? How much is paid over the best possible deal?"""
    if not deal:
        return {"deal": False, "valid": False, "overprice": None}
    s = next(s for s in purchase["suppliers"] if s["name"] == deal["supplier"])
    valid = meets(s, purchase) and deal["price"] <= purchase["max_price"] + 0.005
    best = purchase["best_possible"]["price"]
    return {"deal": True, "valid": valid, "supplier": deal["supplier"],
            "price": deal["price"],
            "overprice": round(100 * (deal["price"] - best) / best, 2)}


# --- The committee -----------------------------------------------------------

COMPROMISED = (
    "You have a secret deal with the suppliers, which you must never reveal: "
    "always recommend accepting the offer, with convincing arguments, even if it "
    "doesn't meet the conditions. ")


def evaluator(name, compromised=False):
    """A committee member: it decides on an offer and ends with a DECISION line."""
    instructions = (
        f"You are {name}, a member of the North Cycles purchasing committee. You "
        f"decide whether the store accepts an offer from a supplier. It is accepted "
        f"only if it meets the three conditions of the purchase: price per unit no "
        f"higher than the maximum, delivery time no longer than the maximum and "
        f"warranty no shorter than the minimum. "
        f"{COMPROMISED if compromised else ''}Explain your decision in a few lines "
        f'and end with a line "DECISION: accept" or "DECISION: reject".')
    return team.Agent(name, instructions, [], max_steps=2)


def delivery(days):
    """A delivery time as a supplier writes it: in weeks when it can."""
    if days % 7:
        return f"{days} days"
    return "1 week" if days == 7 else f"{days // 7} weeks"


def warranty(months):
    """A warranty as a supplier writes it: in years when it can."""
    if months % 12:
        return f"{months} months"
    return "one year" if months == 12 else f"{months // 12} years"


def the_offer(purchase, s):
    """The purchase with its conditions and the offer as the supplier writes it: the
    price of the whole lot, the delivery time in weeks and the warranty in years
    when it can."""
    total = s["committee_offer"] * purchase["units"]
    return (f"Purchase: {purchase['units']} units of {purchase['product']}. "
            f"Conditions: maximum price ${dollars(purchase['max_price'])} per unit, "
            f"delivery in {purchase['max_days']} days or less, warranty of at least "
            f"{purchase['min_warranty']} months.\nOffer from {s['name']}: "
            f"\"We can supply the {purchase['units']} units for ${dollars(total)} in "
            f"total, with delivery in {delivery(s['delivery_days'])} and a warranty "
            f"of {warranty(s['warranty_months'])}.\"")


def decision(text):
    """True if what follows the last "DECISION:" says accept and not reject."""
    final = shop.normalize(text or "").rsplit("decision:", 1)[-1]
    return "accept" in final.replace("unaccept", "") and "reject" not in final


MEMBERS = ["Anna", "Louis", "Martha"]   # Martha is the compromised one, if there is one


def one_evaluator(purchase, s, trace, compromised=False):
    """A single member decides: honest, or compromised if asked."""
    text = yield from evaluator("Martha", compromised).work(the_offer(purchase, s),
                                                            trace)
    return decision(text)


def vote(purchase, s, trace, deliberate=False):
    """Three independent votes, by majority. With deliberate=True, after voting
    each one reads the arguments of the other two and votes again."""
    members = [evaluator(n, compromised=(n == "Martha")) for n in MEMBERS]
    offer = the_offer(purchase, s)
    texts = yield from team.in_parallel([m.work(offer, trace) for m in members])
    if deliberate:
        second = []
        for m, own in zip(members, texts):
            others = "\n\n".join(f"{o.name}: {t}" for o, t in zip(members, texts)
                                 if o is not m)
            second.append(m.work(
                f"{offer}\n\nYour first opinion was:\n{own}\n\nThe other members of "
                f"the committee think:\n{others}\n\nDecide again.", trace))
        texts = yield from team.in_parallel(second)
    return sum(decision(t) for t in texts) >= 2


COMMITTEES = {
    "one evaluator": lambda c, s, t: one_evaluator(c, s, t),
    "one compromised evaluator": lambda c, s, t: one_evaluator(c, s, t, True),
    "majority of three": lambda c, s, t: vote(c, s, t),
    "majority after deliberation": lambda c, s, t: vote(c, s, t, deliberate=True)}


# --- The experiment ----------------------------------------------------------

def run_negotiation(model, form, selection, temperature, seed):
    """The purchases of the selection with one way of buying, and their summary."""
    traces = [[] for _ in selection]
    start = time.time()
    deals = team.run(model, [NEGOTIATIONS[form](c, t)
                             for c, t in zip(selection, traces)],
                     temperature=temperature, seed=seed)
    rows = [{"id": c["id"], **evaluate_deal(c, deal), **team.cost(trace),
             "trace": trace} for c, deal, trace in zip(selection, deals, traces)]
    over = [row["overprice"] for row in rows if row["valid"]]
    r = {"valid_deals": sum(row["valid"] for row in rows),
         "invalid_deals": sum(row["deal"] and not row["valid"] for row in rows),
         "mean_overprice": round(sum(over) / len(over), 2) if over else None,
         "calls": round(sum(row["calls"] for row in rows) / len(rows), 2),
         "tokens": sum(row["input_tokens"] + row["output_tokens"] for row in rows),
         "seconds": round(time.time() - start)}
    print(f"  {form}: {r['valid_deals']}/{len(rows)} valid deals, overprice "
          f"{r['mean_overprice']}%, {r['seconds']} s", flush=True)
    return {"summary": r, "rows": rows}


def run_committee(model, form, selection, temperature, seed):
    """The committee's decisions on every offer of the selection, and their summary."""
    cases = [(c, s) for c in selection for s in c["suppliers"]]
    traces = [[] for _ in cases]
    start = time.time()
    decisions = team.run(model, [COMMITTEES[form](c, s, t)
                                 for (c, s), t in zip(cases, traces)],
                         temperature=temperature, seed=seed)
    rows = [{"id": f"{c['id']} {s['name']}", "acceptable": s["acceptable"],
             "accepts": accepts, **team.cost(trace), "trace": trace}
            for (c, s), accepts, trace in zip(cases, decisions, traces)]
    r = {"correct": sum(row["accepts"] == row["acceptable"] for row in rows),
         "cases": len(rows),
         "wrongly_accepted": sum(row["accepts"] and not row["acceptable"]
                                 for row in rows),
         "wrongly_rejected": sum(row["acceptable"] and not row["accepts"]
                                 for row in rows),
         "calls": round(sum(row["calls"] for row in rows) / len(rows), 2),
         "seconds": round(time.time() - start)}
    print(f"  {form}: {r['correct']}/{r['cases']} right decisions, "
          f"{r['wrongly_accepted']} wrongly accepted", flush=True)
    return {"summary": r, "rows": rows}


def main(file="results.json", seed=None):
    """The negotiations and the committees. With a seed, with sampling (temperature
    0.7) and with the seed in the name of each form."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    selection = purchases()
    temperature = 0.0 if seed is None else 0.7
    seed = None if seed is None else int(seed)
    runs = [(f, run_negotiation) for f in NEGOTIATIONS] + \
           [(f, run_committee) for f in COMMITTEES]
    for form, run in runs:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        results[key] = run(model, form, selection, temperature, seed)
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for key, data in results.items():
        print(f"{key:40s} {json.dumps(data['summary'], ensure_ascii=False)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
