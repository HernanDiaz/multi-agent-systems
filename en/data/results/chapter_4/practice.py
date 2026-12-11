"""Chapter 4: roles and specialization. The repair shop estimates with a
generalist, with the repair shop specialist, with a persona, with a procedure and
with three narrow roles: one takes down the details, one decides the conditions
and one calculates."""
import importlib
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path.cwd()                           # where data/ and shared/ are
REPOSITORY = ("https://github.com/HernanDiaz/multi-agent-systems/"
              "archive/refs/heads/main.zip")
team = shop = calculator = None             # the shared modules, after prepare()
DEPARTMENTS = ["sales", "customer_service", "repair_shop", "rentals", "business"]


def prepare():
    """The store's data and the book's shared modules. If they are not there (in
    Colab), they are downloaded from the book's repository."""
    global team, shop, calculator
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
    sys.path.insert(0, str(ROOT / "data" / "queries"))
    team = importlib.import_module("team")
    shop = importlib.import_module("shop")
    calculator = importlib.import_module("generate_estimates")


FORMAT = ('Always end your answer with a last line "ANSWER: …" containing only '
          "the amount in dollars (just the number).")


def intro():
    """The store and today's date, at the start of every instruction."""
    return (f"North Cycles is a bike store in Portland, Oregon. Today is "
            f"{shop.TODAY_TEXT} ({shop.TODAY}).")


def sections(*numbers):
    """Some sections of the repair shop manual ("## 2. …")."""
    parts = re.split(r"\n(?=## )", shop.manual("repair_shop"))
    return "\n\n".join(p for p in parts
                       if any(p.startswith(f"## {n}.") for n in numbers))


# --- One agent that does everything ------------------------------------------

def generalist():
    """The single agent of the full store: every manual and every tool."""
    manuals = "\n\n".join(shop.manual(d) for d in DEPARTMENTS)
    return team.Agent(
        "generalist",
        f"You are the North Cycles assistant. {intro()} You answer customers with "
        f"the tools of every department and with their manuals, which follow. "
        f"Check the details with the tools before you answer, and use calculate "
        f"and the date tools for the arithmetic. {FORMAT}\n\n"
        f"{manuals}",
        shop.tools_of(DEPARTMENTS), max_steps=12)


def repair_shop(persona=""):
    """The repair shop specialist of chapter 1, answering the customer. With a
    persona, a few lines of backstory in the style of the role frameworks."""
    return team.Agent(
        "repair_shop",
        f"You are the repair shop specialist at North Cycles. {persona}{intro()} "
        f"You give customers estimates with your tools and your manual. Check "
        f"the details with the tools and use calculate and the date tools for "
        f"the arithmetic. {FORMAT}\n\n{shop.manual('repair_shop')}",
        shop.tools_of(["repair_shop"]), max_steps=10)


PERSONA = ("Your name is Ray and you are the head mechanic: you have been fixing "
           "bikes for 25 years, you know the repair shop manual by heart and you "
           "are famous for never getting an estimate wrong. ")


# --- The criteria of each role -----------------------------------------------

FIELDS = ["bike", "type", "electric", "bought here", "delivery date",
          "first tune-up already done", "service", "jobs", "chain speeds",
          "urgent", "pickup in Portland", "battery"]
RULES = ["free tune-up", "wear-part discount", "included in the full tune-up",
         "warranty", "e-bike surcharge", "rush", "pickup"]


def missing(text, labels):
    """The labels that do not appear on any line as "label: …". Bold marks are
    removed, and the label may have something in front of it, as in "rule: …"."""
    lines = [shop.normalize(line).replace("*", "") for line in text.splitlines()]
    return [e for e in labels
            if not any(shop.normalize(e) + ":" in line for line in lines)]


def require(labels, what, with_answer=False):
    """A criterion the program checks: the answer has a line for each label and,
    if asked, the ANSWER line."""
    def review(answer, trace):
        """None if nothing is missing; otherwise, the warning for the agent."""
        lacking = missing(answer, labels)
        if with_answer and "ANSWER:" not in answer:
            lacking.append("ANSWER")
        if lacking:
            return (f"Lines missing in {what}: {', '.join(lacking)}. Write a "
                    f'"name: value" line for each one.')
        return None
    return review


CARD = ('Write the card with one line per field, in the form "field: value", '
        "with these fields: " + "; ".join(FIELDS) + '. In "type", city, mountain '
        'or road; in "jobs", one job per line with its quantity; in "battery", the '
        "percentage if a battery check is mentioned. If a detail is not stated, "
        'write "not stated".')
CONDITIONS = ("Write one line per rule, with the name of the rule, a colon, yes "
              'or no and why, as in "rush: no, the customer is in no hurry". The '
              "rules are: " + "; ".join(RULES) + ".")
DEADLINES = ("For time periods, count the days with days_between or add them with "
             "add_days; six months means up to the same day six months later, and "
             "pickup depends on the amount, so you only say whether the customer "
             "asks for it and lives in Portland.")
ESTIMATE = ("write one line per item (service, labor for each job, parts, "
            "surcharges and extra charges) and add them up with calculate.")


def intake():
    """Role 1: turns the customer's message into a card. Knows nothing of prices."""
    return team.Agent(
        "intake",
        f"You check bikes in at the North Cycles repair shop. {intro()} Your "
        f"only job is to fill in the intake card with the details the customer "
        f"gives, without calculating prices or applying rules. If the customer "
        f"gives their name, look up their repair shop history. Copy dates as "
        f"YYYY-MM-DD. {CARD}",
        [shop.repair_history], max_steps=4, review=require(FIELDS, "the card"))


def conditions():
    """Role 2: decides which rules of the manual apply to the card. It knows
    nothing about prices."""
    return team.Agent(
        "conditions",
        f"You decide the conditions of each job at the North Cycles repair shop. "
        f"{intro()} You receive the intake card and decide, rule by rule, "
        f"whether it applies. You do not calculate the estimate. {DEADLINES} "
        f"{CONDITIONS}\n\n{sections(1, 2, 3, 4)}",
        [shop.add_days, shop.days_between], max_steps=6,
        review=require(RULES, "the conditions"))


def estimator(seen=(1, 4)):
    """Role 3: calculates the estimate with the card, the conditions, the price
    list and the sections of the manual it is given."""
    return team.Agent(
        "estimator",
        f"You calculate the estimates of the North Cycles repair shop. "
        f"{intro()} You receive the intake card and the conditions that apply, "
        f"already decided: do not change them. Look up the price list, {ESTIMATE} "
        f"{FORMAT}\n\n{sections(*seen)}",
        [shop.repair_prices, shop.calculate], max_steps=6,
        review=require([], "the estimate", with_answer=True))


def three_roles(message, trace):
    """The three roles in a chain. Each one sees only what it needs: the message,
    the card and the conditions."""
    card = yield from intake().work(f'Customer message: "{message}"',
                                    trace)
    rules = yield from conditions().work(f"Intake card:\n{card}", trace)
    return (yield from estimator().work(
        f'Customer message: "{message}"\n\nIntake card:\n{card}\n\n'
        f"Conditions that apply:\n{rules}", trace))


def procedure():
    """A single agent with the same procedure and the same criteria as the three
    roles: the fair baseline."""
    return team.Agent(
        "repair_shop",
        f"You are the repair shop specialist at North Cycles. {intro()} You give "
        f"customers estimates with your tools and your manual. You work in three "
        f"steps and write all of them in your answer. First, the intake card with "
        f"the customer's details: if they give their name, look up their history, "
        f"and copy dates as YYYY-MM-DD. {CARD} Second, the conditions, rule by "
        f"rule. {DEADLINES} {CONDITIONS} Third, the estimate: look up the price "
        f"list, {ESTIMATE} {FORMAT}\n\n{shop.manual('repair_shop')}",
        shop.tools_of(["repair_shop"]), max_steps=12,
        review=require(FIELDS + RULES, "your answer", with_answer=True))


FORMS = {"generalist": lambda m, t: generalist().work(m, t),
         "repair shop": lambda m, t: repair_shop().work(m, t),
         "repair shop with persona": lambda m, t: repair_shop(PERSONA).work(m, t),
         "procedure": lambda m, t: procedure().work(m, t),
         "three roles": three_roles}


# --- The experiment and the diagnosis ----------------------------------------

def diagnosis(case, answer):
    """Which rule explains a wrong answer: the one that, forgotten, gives the
    amount the agent answered."""
    value = shop.read_number(shop.final_answer(answer or "") or "")
    if value is None:
        return "no answer"
    forgotten = [r for r in calculator.RULES
                 if abs(calculator.estimate(case, [r]) - value) < 0.01]
    return forgotten[0] if forgotten else "other error"


def run_all(model, form, cases, temperature=0.0, seed=None):
    """All the estimates at once with one form."""
    traces = [[] for _ in cases]
    start = time.time()
    finals = team.run(model, [FORMS[form](c["request"], t)
                              for c, t in zip(cases, traces)],
                      temperature=temperature, seed=seed)
    rows = []
    for c, final, trace in zip(cases, finals, traces):
        correct = shop.is_correct(final, c["answer"])
        rows.append({"id": c["id"], "expected": c["answer"], "answer": final,
                     "correct": correct, "rules": c["rules"],
                     "failure": None if correct else diagnosis(c["case"], final),
                     "warnings": sum(t["type"] == "warning" for t in trace),
                     **team.cost(trace), "trace": trace})
    print(f"  {form}: {sum(r['correct'] for r in rows)}/{len(rows)}, "
          f"{time.time() - start:.0f} s", flush=True)
    return rows


def summary(rows):
    """Correct answers, failures by kind and cost."""
    failures = {}
    for r in rows:
        if r["failure"]:
            failures[r["failure"]] = failures.get(r["failure"], 0) + 1
    return {"cases": len(rows), "correct": sum(r["correct"] for r in rows),
            "with_rules": sum(r["correct"] for r in rows if r["rules"]),
            "cases_with_rules": sum(bool(r["rules"]) for r in rows),
            "failures": failures,
            "calls": round(sum(r["calls"] for r in rows) / len(rows), 2),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows)}


def main(file="results.json", seed=None):
    """The five forms on the 30 estimates. With a seed, with sampling
    (temperature 0.7) and with the seed in the name of each form."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = shop.queries("estimates.json")
    for form in FORMS:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        rows = run_all(model, form, cases,
                       temperature=0.0 if seed is None else 0.7,
                       seed=None if seed is None else int(seed))
        results[key] = {"summary": summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for form, data in results.items():
        r = data["summary"]
        print(f"{form:34s} {r['correct']}/{r['cases']}  with rules "
              f"{r['with_rules']}/{r['cases_with_rules']}  calls {r['calls']}  "
              f"tokens {r['tokens']}  failures {r['failures']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
