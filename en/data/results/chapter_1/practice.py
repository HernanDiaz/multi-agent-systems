"""Chapter 1: why several agents. A single agent against a team."""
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
    print(f"{len(shop.queries())} queries; departments: "
          f"{', '.join(shop.TOOLS)}")


# --- The instructions ----------------------------------------------------------

FORMAT = ('Always end your answer with a last line "ANSWER: …" containing only '
          'what was asked: an amount in dollars (just the number), a date as '
          'YYYY-MM-DD, "yes" or "no", or the word asked for.')


def intro():
    """The store and today's date, at the start of every agent's instructions."""
    return (f"North Cycles is a bike store in Portland, Oregon. Today is "
            f"{shop.TODAY_TEXT} ({shop.TODAY}).")


def single_agent(departments):
    """A single agent with the tools and the manuals of every department."""
    manuals = "\n\n".join(shop.manual(d) for d in departments)
    names = ", ".join(shop.NAMES[d] for d in departments)
    instructions = (
        f"You are the North Cycles assistant. {intro()} You answer customers with "
        f"the tools of every department ({names}) and with their manuals, which "
        f"follow. Check the data with the tools before you answer, and use calculate "
        f"and the date tools for the arithmetic. "
        f"{FORMAT}\n\n{manuals}")
    return team.Agent("assistant", instructions,
                      shop.tools_of(departments), max_steps=12)


def specialist(department):
    """An agent that only knows its own department: its manual and its tools."""
    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles. "
        f"{intro()} You receive questions from the store's front desk and you "
        f"answer them with your tools and your manual. Check the data with the "
        f"tools, and use calculate and the date tools for the arithmetic. "
        f"Answer with the specific data you are asked for and with anything you "
        f"have found out that is useful.\n\n{shop.manual(department)}")
    return team.Agent(department, instructions,
                      shop.tools_of([department]), max_steps=10)


WHAT_IT_DOES = {"sales": "catalog, prices, stock, shipping and payments",
                "customer_service": "customers (city, details), orders, returns, "
                                    "exchanges and warranty",
                "repair_shop": "tune-ups, repairs, repair prices, history and schedule",
                "rentals": "bike rentals, deposits, insurance and guided rides",
                "business": "fleet purchases, leasing and maintenance for businesses"}


def front_desk(departments, trace, customer_message=None):
    """The front desk: it has no data of its own and asks the specialists with a
    tool, consult, that sets the specialist to work and waits for its answer. With
    customer_message, consult also passes the specialist the customer's original
    message, as it arrived."""
    specialists = {d: specialist(d) for d in departments}
    listing = "; ".join(f"{d}: {WHAT_IT_DOES[d]}" for d in departments)

    @team.tool(f"Asks a department of the store a question and returns its "
               f"answer. Departments: {listing}.",
               department=f"One of: {', '.join(departments)}",
               question="The full question, with all the data it needs")
    def consult(department, question):
        """Sets the department's specialist to work on the question."""
        key = shop.normalize(department).strip().replace(" ", "_")
        if key not in specialists:
            return {"error": f"Unknown department: use {', '.join(departments)}."}
        task = question
        if customer_message:
            task = (f'Customer message, as it arrived: "{customer_message}"\n\n'
                    f"What the front desk needs to know from your department: "
                    f"{question}\n\nAnswer with the complete result of your part, "
                    f"with the arithmetic already done, and with any customer "
                    f"details you looked up that may help the front desk.")
        answer = yield from specialists[key].work(task, trace)
        return {"department": key, "answer": answer or "(no answer)"}

    instructions = (
        f"You are the front desk at North Cycles. {intro()} You have no data of "
        f"your own: to answer a customer, you ask the departments with consult (one "
        f"or several) and combine their answers. Pass them all the customer details "
        f"they need. Use calculate and the date tools for the arithmetic. "
        f"{FORMAT}")
    return team.Agent("front_desk", instructions,
                      [consult] + shop.COMMON, max_steps=10)


# --- The experiment ------------------------------------------------------------

def run_all(model, form, departments, cases, temperature=0.0, seed=None):
    """All the queries at once, with a single agent or with the team. Returns a
    row per query: correct or not, answer, model calls, tokens and trace."""
    traces = [[] for _ in cases]
    if form == "single agent":
        jobs = [single_agent(departments).work(c["request"], trace)
                for c, trace in zip(cases, traces)]
    elif form == "team":
        jobs = [front_desk(departments, trace).work(c["request"], trace)
                for c, trace in zip(cases, traces)]
    else:   # "team with the message"
        jobs = [front_desk(departments, trace, c["request"]).work(
                    c["request"], trace) for c, trace in zip(cases, traces)]
    start = time.time()
    finals = team.run(model, jobs, temperature=temperature, seed=seed)
    rows = [{"id": c["id"], "departments": c["departments"], "expected": c["answer"],
             "answer": final, "correct": shop.is_correct(final, c["answer"]),
             **team.cost(trace), "trace": trace}
            for c, final, trace in zip(cases, finals, traces)]
    print(f"  {form} {sum(r['correct'] for r in rows)}/{len(rows)} correct, "
          f"{time.time() - start:.0f} s", flush=True)
    return rows


def summary(rows):
    """Correct answers and cost, in total and separating the queries of one
    department from those of several."""
    def part(selection):
        """Count, correct answers, calls and tokens of some of the rows."""
        return {"queries": len(selection),
                "correct": sum(r["correct"] for r in selection),
                "calls": sum(r["calls"] for r in selection),
                "tokens": sum(r["input_tokens"] + r["output_tokens"]
                              for r in selection)}
    return {"total": part(rows),
            "one_department": part([r for r in rows if len(r["departments"]) == 1]),
            "several": part([r for r in rows if len(r["departments"]) > 1])}


STORES = {"small": ["sales", "customer_service", "repair_shop"],
          "full": ["sales", "customer_service", "repair_shop", "rentals", "business"]}


FORMS = ["single agent", "team", "team with the message"]
TRACES = ROOT / "data" / "traces" / "team_chapter1.json"   # read by chapter 11


def main(file="results.json"):
    """The three ways of working in the small store and in the full one."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    for name, departments in STORES.items():
        cases = [c for c in shop.queries()
                 if set(c["departments"]) <= set(departments)]
        print(f"== {name.capitalize()} store: {len(departments)} departments, "
              f"{len(cases)} queries")
        for form in FORMS:
            if f"{name} · {form}" in results:   # already done in another run
                continue
            rows = run_all(model, form, departments, cases)
            results[f"{name} · {form}"] = {"summary": summary(rows),
                                           "rows": rows}
            Path(file).write_text(json.dumps(results, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    for key, data in results.items():
        r = data["summary"]
        print(f"{key:28s} total {r['total']['correct']}/{r['total']['queries']}"
              f"  one {r['one_department']['correct']}/{r['one_department']['queries']}"
              f"  several {r['several']['correct']}/{r['several']['queries']}"
              f"  tokens {r['total']['tokens']}")
    saved = {k: results[k]["rows"] for k in ("full · team",
                                              "full · team with the message")
             if k in results}
    TRACES.parent.mkdir(parents=True, exist_ok=True)
    TRACES.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
