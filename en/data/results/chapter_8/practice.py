"""Chapter 8: shared memory. Several departments prepare a campaign flyer together,
and each one puts in its offers. We compare five ways of sharing what they know:
nothing, everything passed on in messages, a shared blackboard in turns and a
shared blackboard in parallel that reserves the products, alone or with what's free."""
import importlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from collections import Counter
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


def flyers():
    """The eight campaign flyers of the bank."""
    return json.loads((ROOT / "data" / "campaigns" / "campaigns.json")
                      .read_text(encoding="utf-8"))


# --- What each department is asked for ---------------------------------------

WHAT_IT_OFFERS = {
    "sales": "a catalog bike at a discount",
    "business": "a fleet of {fleet} identical catalog bikes, with one price for "
                "the whole set",
    "repair_shop": "a bundle of one repair shop service (a tune-up or a check) and "
                   "one store accessory (not a bike)",
    "rentals": "a bundle of one day's rental of a fleet bike, or a guided ride, "
               "and one store accessory (not a bike)"}
OWN_TOOLS = {"sales": [], "business": [],
             "repair_shop": ["repair_prices"], "rentals": ["rental_prices"]}


def rules(flyer):
    """The flyer's rules, with its numbers."""
    return (f"Flyer rules, the same for every department: the campaign price of an "
            f"offer cannot be more than {flyer['max_discount']}% below the "
            f"regular price; every store product in an offer (bike or accessory) "
            f"must have at least {flyer['min_units']} units in the warehouse, "
            f"adding up all the sizes (and a fleet, at least as many as the bikes "
            f"it includes); and no product can appear in two offers of the flyer, "
            f"even if they come from different departments.")


def task(flyer, department, at_once=True):
    """What a department is asked to do for a flyer."""
    how_many = flyer["offers"][department]
    others = [d for d in flyer["offers"] if d != department]
    return (f'We are preparing the flyer for the "{flyer["name"]}" campaign '
            f"({flyer['dates']}). The offers come from {', '.join(flyer['offers'])}. "
            f"You have {how_many} offer{'s' if how_many > 1 else ''} to make, each "
            f"one {WHAT_IT_OFFERS[department].format(fleet=flyer['fleet'])}.\n\n"
            f"{rules(flyer)}\n\nThe other departments ({', '.join(others)}) "
            f"prepare their offers "
            f"{'at the same time as you' if at_once else 'in turns'}. Check prices "
            f"and units with the tools, calculate the regular price (the sum of the "
            f"prices of what goes into the offer) and register each offer with "
            f"propose_offer. "
            f"When you finish, reply with a summary of your offers.")


# --- The flyer and the blackboard --------------------------------------------

class Flyer:
    """What gets decided in a flyer: the registered offers and, if there is a
    blackboard, its notes. With reserve=True, a product that is already in an
    offer cannot be used again."""

    def __init__(self, reserve=False, free=False):
        self.offers = []
        self.notes = []
        self.reserve = reserve
        self.free = free

    def unused(self):
        """The catalog bikes and accessories that are not in any offer yet."""
        used = {p for o in self.offers for p in from_the_store(o["products"])}
        return [p["name"] for p in shop.CATALOG.values()
                if shop.normalize(p["name"]) not in used]

    def propose_tool(self, department):
        """The propose_offer tool of a department, which writes in this flyer."""
        @team.tool("Registers an offer in the flyer.",
                   products='What goes into the offer, separated by "+", with the '
                            "exact names from the catalog or the price lists, for "
                            'example "basic tune-up + U-Lock"',
                   regular_price="The sum of the regular prices, in dollars "
                                 "(number)",
                   campaign_price="The offer's price, in dollars (number)")
        def propose_offer(products, regular_price, campaign_price):
            """Registers the offer; with reserve, only if no product is taken."""
            if self.reserve:
                used = {p for o in self.offers for p in from_the_store(o["products"])}
                repeats = [p for p in from_the_store(products) if p in used]
                if repeats:
                    return {"error": f"Already in another offer: {', '.join(repeats)}. "
                                     f"Choose another product."}
            self.offers.append({"department": department, "products": products,
                                "regular_price": regular_price,
                                "campaign_price": campaign_price})
            return {"registered": True}
        return propose_offer

    def blackboard_tools(self, department):
        """The read_blackboard and write_down tools of a department."""
        @team.tool("Reads the shared blackboard: the offers already registered by "
                   "all the departments and the notes they have left.")
        def read_blackboard():
            """The offers, the notes and, with free, what is still unused."""
            board = {"offers": [f"{o['department']}: {o['products']} "
                                f"(${o['campaign_price']})" for o in self.offers],
                     "notes": self.notes or "(none)"}
            if self.free:
                board["unused"] = self.unused()
            return board

        @team.tool("Leaves a note on the shared blackboard for the other "
                   "departments: a piece of data you have checked or a "
                   "decision.",
                   note="The note, short")
        def write_down(note):
            """Adds the note, signed with the department."""
            self.notes.append(f"{department}: {note}")
            return {"noted": True}
        return [read_blackboard, write_down]


BLACKBOARD = ("There is a shared blackboard for the whole flyer. Before you look "
              "anything up, read it with read_blackboard: another department may "
              "already have checked what you are looking for or chosen the product "
              "you were planning to use. Use write_down to note the data you check "
              "that may help others, such as a product's price and units. ")


def all_registered(name, how_many, record):
    """The department's gate: it cannot finish without having registered all its
    offers with propose_offer."""
    def review(response, trace):
        """None if every offer is registered; otherwise, the warning."""
        done = sum(o["department"] == name for o in record.offers)
        if done < how_many:
            return (f"You have registered {done} of your {how_many} offers. An "
                    f"offer only goes into the flyer if you register it with "
                    f"propose_offer; register the missing ones before you finish.")
        return None
    return review


def department(name, flyer, record, blackboard=False):
    """A department's agent, with the catalog tools, its own ones, propose_offer
    and, if there is a blackboard, read_blackboard and write_down."""
    own = [getattr(shop, t) for t in OWN_TOOLS[name]]
    tools = ([shop.find_product, shop.get_stock] + own
             + [shop.calculate, record.propose_tool(name)]
             + (record.blackboard_tools(name) if blackboard else []))
    instructions = (
        f"You are the {shop.NAMES[name]} lead at North Cycles, a bike store in "
        f"Portland, Oregon. You prepare your department's offers for a campaign "
        f"flyer, together with other departments. "
        f"{BLACKBOARD if blackboard else ''}Use calculate for the arithmetic.")
    return team.Agent(name, instructions, tools, max_steps=20,
                      review=all_registered(name, flyer["offers"][name], record))


# --- The five forms ----------------------------------------------------------

def separately(flyer, trace):
    """Each department works at the same time as the others, knowing nothing of
    them."""
    record = Flyer()
    jobs = [department(d, flyer, record).work(task(flyer, d), trace)
            for d in flyer["offers"]]
    yield from team.in_parallel(jobs)
    return record


def what_it_did(trace, agent):
    """Everything an agent did, as it was left in the trace: what it wrote and
    every tool it used, with its result."""
    lines = []
    for step in trace:
        if step["agent"] != agent or step["type"] == "task":
            continue
        if step["type"] == "tool":
            lines.append(f"[{agent}] {step['name']}"
                         f"({json.dumps(step['arguments'], ensure_ascii=False)}) → "
                         f"{json.dumps(step['result'], ensure_ascii=False)}")
        elif step["text"].split("<tool_call>")[0].strip():
            lines.append(f"[{agent}] {step['text'].split('<tool_call>')[0].strip()}")
    return "\n".join(lines)


def by_messages(flyer, trace):
    """The departments work one after another, and each one gets everything the
    previous ones did."""
    record = Flyer()
    previous = []
    for d in flyer["offers"]:
        history = "\n\n".join(what_it_did(trace, a) for a in previous)
        text = task(flyer, d, at_once=False) + (
            f"\n\nBefore you, {', '.join(previous)} worked on it. This is everything "
            f"they did:\n\n{history}" if previous else "")
        yield from department(d, flyer, record).work(text, trace)
        previous.append(d)
    return record


def with_blackboard(flyer, trace):
    """One after another, but without passing anything on: they all read and
    write on the blackboard."""
    record = Flyer()
    for d in flyer["offers"]:
        yield from department(d, flyer, record, blackboard=True).work(
            task(flyer, d, at_once=False), trace)
    return record


def blackboard_in_parallel(flyer, trace):
    """All at once on the blackboard, which does not allow a reserved product."""
    record = Flyer(reserve=True)
    jobs = [department(d, flyer, record, blackboard=True)
            .work(task(flyer, d), trace) for d in flyer["offers"]]
    yield from team.in_parallel(jobs)
    return record


def blackboard_with_free(flyer, trace):
    """Like the blackboard in parallel, but the blackboard also shows the catalog
    bikes and accessories that are not in any offer yet."""
    record = Flyer(reserve=True, free=True)
    jobs = [department(d, flyer, record, blackboard=True)
            .work(task(flyer, d), trace) for d in flyer["offers"]]
    yield from team.in_parallel(jobs)
    return record


FORMS = {"separately": separately, "by messages": by_messages,
         "blackboard": with_blackboard,
         "blackboard in parallel": blackboard_in_parallel,
         "blackboard with what's free": blackboard_with_free}


# --- Checking the flyer against the rules ------------------------------------

def parts(products):
    """The products of an offer, normalized: "Basic tune-up + U-Lock" gives
    {"basic tune-up", "u-lock"}. An en dash counts as a hyphen."""
    return {shop.normalize(p).replace("–", "-").strip(" .")
            for p in str(products).split("+") if p.strip()}


def known_prices():
    """Normalized name → (kind, price, units) of everything that can be offered."""
    known = {}
    for p in shop.CATALOG.values():
        units = sum(shop.STOCK.get(p["ref"], {}).get("units", {})
                    .values())
        kind = "bike" if p["category"].endswith("bikes") else "accessory"
        known[shop.normalize(p["name"])] = (kind, p["price"], units)
    for service, data in shop.REPAIR_SHOP["services"].items():
        known[shop.normalize(service)] = ("repair", data["price"], None)
    for bike, data in shop.RENTALS["fleet"].items():
        known[shop.normalize(bike)] = ("rental", data["per_day"], None)
    for ride, data in shop.RENTALS["rides"].items():
        known[shop.normalize(ride).replace("–", "-")] = ("rental", data["price"],
                                                         None)
    return known


def recognize(part, known):
    """The longest known name that appears in a part of the offer."""
    found = [n for n in known if n in part]
    return max(found, key=len) if found else None


def from_the_store(products):
    """The bikes and accessories of an offer, by their catalog name."""
    known = known_prices()
    names = {recognize(p, known) for p in parts(products)}
    return {n for n in names if n and known[n][0] in ("bike", "accessory")}


COMPOSITION = {"sales": ["bike"], "business": ["bike"],
               "repair_shop": ["repair", "accessory"],
               "rentals": ["rental", "accessory"]}


def check(flyer, offers):
    """Checks each offer against the rules. Returns one row per offer with its
    failures and the flyer's summary."""
    known = known_prices()
    seen = Counter()
    rows = []
    for offer in offers:
        d = offer["department"]
        failures = []
        names = [recognize(p, known) for p in parts(offer["products"])]
        if None in names or sorted(known[n][0] for n in names) != \
                sorted(COMPOSITION[d]):
            failures.append("composition")
        else:
            times = flyer["fleet"] if d == "business" else 1
            regular = sum(known[n][1] for n in names) * times
            minimum = max(flyer["min_units"], times)
            if any(known[n][2] is not None and known[n][2] < minimum
                   for n in names):
                failures.append("units")
            stated = shop.read_number(str(offer["regular_price"])) or -1
            campaign = shop.read_number(str(offer["campaign_price"])) or -1
            if abs(stated - regular) > 0.01:
                failures.append("regular price")
            if not regular * (1 - flyer["max_discount"] / 100) - 0.01 <= \
                    campaign <= regular + 0.01:
                failures.append("discount")
            if any(seen[n] for n in names if known[n][0] in ("bike",
                                                             "accessory")):
                failures.append("repeat")
            seen.update(n for n in names if known[n][0] in ("bike", "accessory"))
        rows.append({**offer, "failures": failures})
    requested = sum(flyer["offers"].values())
    good = Counter(r["department"] for r in rows if not r["failures"])
    valid = sum(min(good[d], flyer["offers"][d]) for d in flyer["offers"])
    return rows, {"requested": requested, "registered": len(offers),
                  "valid": valid,
                  "repeats": sum("repeat" in r["failures"] for r in rows),
                  "other_failures": sum(bool(set(r["failures"]) - {"repeat"})
                                        for r in rows)}


def repeated_lookups(trace):
    """Lookups in the catalog or the price lists that another department of the
    same flyer had already made: repeated work."""
    made, repeated = {}, 0
    for step in trace:
        if step["type"] != "tool" or step["name"] not in (
                "find_product", "get_stock", "repair_prices",
                "rental_prices"):
            continue
        key = (step["name"], json.dumps(step["arguments"], sort_keys=True,
                                        ensure_ascii=False).lower())
        if key in made and made[key] != step["agent"]:
            repeated += 1
        made.setdefault(key, step["agent"])
    return repeated


# --- The experiment ----------------------------------------------------------

def count_rounds(job, count):
    """Lets a job's requests through and counts how many times it waits for the
    model: the rounds, the job's longest path."""
    response = None
    try:
        while True:
            request = job.send(response)
            count.append(1)
            response = yield request
    except StopIteration as end:
        return end.value


def run_all(model, form, selection, temperature=0.0, seed=None):
    """All the flyers at once with one form. One row per flyer."""
    traces = [[] for _ in selection]
    rounds = [[] for _ in selection]
    jobs = [count_rounds(FORMS[form](f, trace), count)
            for f, trace, count in zip(selection, traces, rounds)]
    start = time.time()
    records = team.run(model, jobs, temperature=temperature,
                       seed=seed)
    rows = []
    for f, record, trace, count in zip(selection, records, traces, rounds):
        offers, counts = check(f, record.offers)
        rows.append({"id": f["id"], **counts, "offers": offers,
                     "notes": record.notes, "rounds": len(count),
                     "repeated_lookups": repeated_lookups(trace),
                     **team.cost(trace), "trace": trace})
    seconds = time.time() - start
    print(f"  {form}: {sum(r['valid'] for r in rows)}/"
          f"{sum(r['requested'] for r in rows)} valid offers, {seconds:.0f} s",
          flush=True)
    return rows, seconds


def summary(rows, seconds):
    """The totals of a form over all its flyers."""
    n = len(rows)
    return {"requested": sum(r["requested"] for r in rows),
            "valid": sum(r["valid"] for r in rows),
            "registered": sum(r["registered"] for r in rows),
            "repeats": sum(r["repeats"] for r in rows),
            "other_failures": sum(r["other_failures"] for r in rows),
            "repeated_lookups": sum(r["repeated_lookups"] for r in rows),
            "calls": round(sum(r["calls"] for r in rows) / n, 2),
            "rounds": round(sum(r["rounds"] for r in rows) / n, 2),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows),
            "seconds": round(seconds)}


def main(file="results.json", seed=None):
    """The five forms on the eight flyers. With a seed, with sampling
    (temperature 0.7) and with the seed in the name of each form."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    selection = flyers()
    for form in FORMS:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        rows, seconds = run_all(model, form, selection,
                                temperature=0.0 if seed is None else 0.7,
                                seed=None if seed is None else int(seed))
        results[key] = {"summary": summary(rows, seconds), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for key, data in results.items():
        r = data["summary"]
        print(f"{key:40s} valid {r['valid']}/{r['requested']}  repeats "
              f"{r['repeats']}  other {r['other_failures']}  repeated lookups "
              f"{r['repeated_lookups']}  rounds {r['rounds']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
