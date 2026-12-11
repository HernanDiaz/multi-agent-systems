"""Chapter 6: swarms in parallel. Two hundred customer reviews and a report for
management: how many complaints there are about each topic and which products gather
the most. One agent that reads everything all at once, one that reads it in chunks,
one after another, and a swarm of agents that read the chunks at the same time."""
import importlib
import io
import json
import re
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
TOPICS = ["delivery", "assembly", "repairs", "service", "price"]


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


def reviews():
    """The two hundred reviews of the bank, with their correct labels."""
    return json.loads((ROOT / "data" / "reviews" / "reviews.json")
                      .read_text(encoding="utf-8"))


TOPICS_EXPLAINED = (
    "The complaint topics are: delivery (shipping: delays, damaged packages, "
    "tracking), assembly (the product arrived badly assembled or badly adjusted), "
    "repairs (tune-ups and repairs at the store's repair shop), service (how the "
    "customer was treated, answers, invoices, returns) and price. If the review "
    "doesn't complain about anything, the topic is none. Praise is not a complaint: "
    "count only what the customer complains about.")


def reader():
    """The agent that reads a chunk of reviews and labels each one."""
    return team.Agent(
        "reader",
        "You read customer reviews of North Cycles, a bike store. "
        f"{TOPICS_EXPLAINED} For each review write one line in the format "
        '"id | product | topic", with the product name exactly as it appears in the '
        "review. Don't write anything else.", max_steps=1)


def as_text(chunk):
    """A chunk of reviews as the agent reads it: one "id: text" per line."""
    return "\n".join(f"{r['id']}: {r['text']}" for r in chunk)


def read_labels(text):
    """The "id | product | topic" lines of an answer, as a dictionary."""
    labels = {}
    for line in (text or "").splitlines():
        parts = [p.strip(" *-") for p in line.split("|")]
        if len(parts) == 3 and re.fullmatch(r"R\d{3}", parts[0]):
            topic = parts[2].lower()
            labels[parts[0]] = {"product": parts[1], "complaint": topic}
    return labels


def report(labels):
    """The reduce step, in code: count complaints by topic and by product."""
    complaints = [e for e in labels.values() if e["complaint"] in TOPICS]
    by_topic = Counter(e["complaint"] for e in complaints)
    by_product = Counter(e["product"] for e in complaints)
    return {"complaints": {t: by_topic[t] for t in TOPICS},
            "products": [p for p, _ in by_product.most_common(3)]}


# --- The ways to write the report --------------------------------------------

def chunks(items, size):
    """The list cut into pieces of "size" items (the last one may be shorter)."""
    return [items[i:i + size] for i in range(0, len(items), size)]


def all_at_once(all_reviews, trace):
    """One agent reads the two hundred reviews and writes the report."""
    agent = team.Agent(
        "analyst",
        "You read customer reviews of North Cycles, a bike store, and prepare a "
        f"report for management. {TOPICS_EXPLAINED} Reply only with a JSON with two "
        'keys: "complaints", with the number of reviews that complain about each '
        'topic (delivery, assembly, repairs, service, price), and "products", with '
        "the three products that gather the most complaints, from most to fewest.",
        max_steps=1)
    text = yield from agent.work(as_text(all_reviews), trace)
    try:
        data = json.loads(re.search(r"\{.*\}", text, re.S).group())
        return {"complaints": {t: int(data["complaints"].get(t, 0)) for t in TOPICS},
                "products": list(data["products"])[:3]}, {}
    except (AttributeError, ValueError, KeyError, TypeError):
        return {"complaints": {t: 0 for t in TOPICS}, "products": []}, {}


def one_after_another(all_reviews, trace, size=10):
    """One agent reads the chunks one at a time: each chunk waits for the previous."""
    labels = {}
    for chunk in chunks(all_reviews, size):
        text = yield from reader().work(as_text(chunk), trace)
        labels.update(read_labels(text))
    return report(labels), labels


def swarm(all_reviews, trace, size=10):
    """One reader per chunk, all at the same time (map); the program combines and
    counts (reduce)."""
    texts = yield from team.in_parallel(
        [reader().work(as_text(c), trace) for c in chunks(all_reviews, size)])
    labels = {}
    for text in texts:
        labels.update(read_labels(text))
    return report(labels), labels


def swarm_agent_reduces(all_reviews, trace, size=10):
    """The same swarm, but the final counts are done by another agent."""
    texts = yield from team.in_parallel(
        [reader().work(as_text(c), trace) for c in chunks(all_reviews, size)])
    labels = {}
    for text in texts:
        labels.update(read_labels(text))
    lines = "\n".join(f"{i} | {e['product']} | {e['complaint']}"
                      for i, e in sorted(labels.items()))
    agent = team.Agent(
        "writer",
        "You receive the customer reviews already labeled, one per line in the "
        'format "id | product | topic". Prepare the report for management. Reply '
        'only with a JSON with two keys: "complaints", with the number of reviews of '
        "each topic (delivery, assembly, repairs, service, price; those with topic "
        'none are not complaints), and "products", with the three products that '
        "gather the most complaints, from most to fewest.", max_steps=1)
    text = yield from agent.work(lines, trace)
    try:
        data = json.loads(re.search(r"\{.*\}", text, re.S).group())
        return {"complaints": {t: int(data["complaints"].get(t, 0)) for t in TOPICS},
                "products": list(data["products"])[:3]}, labels
    except (AttributeError, ValueError, KeyError, TypeError):
        return {"complaints": {t: 0 for t in TOPICS}, "products": []}, labels


# --- The measure -------------------------------------------------------------

def truth(all_reviews):
    """The correct report, counted from the bank's labels."""
    return report({r["id"]: r for r in all_reviews})


def score(done, labels, all_reviews):
    """How far a report is from the correct one, and the labels right one by one."""
    correct = truth(all_reviews)
    error = sum(abs(done["complaints"][t] - correct["complaints"][t]) for t in TOPICS)
    products = sum(p in correct["products"] for p in done["products"])
    # A review with no label counts as "none": readers tend to skip the ones
    # that don't complain, and for the report it makes no difference.
    right = sum(labels.get(r["id"], {}).get("complaint", "none") == r["complaint"]
                for r in all_reviews)
    return {"count_error": error, "products_right": products,
            "labels_right": right if labels else None}


FORMS = {"all at once": all_at_once,
         "one after another": one_after_another,
         "swarm": swarm,
         "swarm, an agent reduces": swarm_agent_reduces,
         "swarm, chunks of 1": lambda r, t: swarm(r, t, 1),
         "swarm, chunks of 50": lambda r, t: swarm(r, t, 50)}


def run_all(model, form, all_reviews, temperature=0.0, seed=None):
    """Writes the report in one form and scores it: one row of the results."""
    trace = []
    model.reset_usage()
    start = time.time()
    [(done, labels)] = team.run(model, [FORMS[form](all_reviews, trace)],
                                temperature=temperature, seed=seed)
    row = {"form": form, "seconds": round(time.time() - start, 1),
           "report": done, **score(done, labels, all_reviews), **team.cost(trace),
           "labels": labels}
    print(f"  {form}: error {row['count_error']}, products "
          f"{row['products_right']}/3, labels {row['labels_right']}, "
          f"{row['seconds']} s, {row['calls']} calls", flush=True)
    return row


def main(file="results.json"):
    """Every form without sampling, and the two that matter most with three seeds."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    all_reviews = reviews()
    print("Correct report:", truth(all_reviews))
    runs = [(f, 0.0, None) for f in FORMS]
    # The two forms that matter most, repeated with sampling.
    runs += [(f, 0.7, s) for f in ("all at once", "swarm") for s in (1, 2, 3)]
    for form, temperature, seed in runs:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        results[key] = run_all(model, form, all_reviews, temperature, seed)
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for key, f in results.items():
        print(f"{key:34s} error {f['count_error']:3d}  products "
              f"{f['products_right']}/3  labels {f['labels_right']}  "
              f"{f['seconds']:7.1f} s  calls {f['calls']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
