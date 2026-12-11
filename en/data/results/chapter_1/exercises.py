"""Runs the chapter 1 exercises that need code and saves their figures.

Usage, from the en/ folder: python data/results/chapter_1/exercises.py
Results: chapter_01/results_exercises.json, which the solutions cite.
"""
import importlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import practice as p  # noqa: E402

OUTPUT = HERE / "results_exercises.json"
SMALL, FULL = p.STORES["small"], p.STORES["full"]

# Exercise 6: five new queries that mix rentals with the repair shop or with sales
NEW = [
    {"id": "N1", "departments": ["rentals", "repair_shop"], "answer": 34.5,
     "request": "I rented an e-bike without the insurance and the shift cable broke. "
                "How much do you charge me for the repair?"},
    {"id": "N2", "departments": ["rentals", "repair_shop"], "answer": 50,
     "request": "I rented a mountain bike with the insurance and, in a crash, the tire "
                "and the inner tube need replacing. How much do I have to pay?"},
    {"id": "N3", "departments": ["rentals", "sales"], "answer": 71,
     "request": "I want to buy the City Helmet in size M in the store and rent a city "
                "bike for the whole day this Saturday, October 10. How much do I pay "
                "in total?"},
    {"id": "N4", "departments": ["rentals"], "answer": "no",
     "request": "Can we rent two e-bikes for the whole day this Sunday, October 11?"},
    {"id": "N5", "departments": ["rentals"], "answer": 102.5,
     "request": "We want to do the Banks–Vernonia Trail ride on Saturday, October "
                "17: two adults and a 12-year-old child, and one of the adults wants "
                "to ride an e-bike. How much do we pay in total?"},
]


def only_with_manuals(manual_departments, tool_departments):
    """Exercise 4: the single agent with the tools of some departments and the
    manuals of others."""
    agent = p.single_agent(manual_departments)
    agent.tools = {t.__name__: t
                   for t in p.shop.tools_of(tool_departments)}
    agent.schemas = [t.schema for t in agent.tools.values()]
    return agent


def front_desk_that_asks(departments, trace, message):
    """Exercise 7: the front desk cannot answer without consulting customer service
    if the message names a customer ("This is …"). The program checks it."""
    agent = p.front_desk(departments, trace, message)

    def review(answer, trace):
        """None if the front desk may answer; otherwise, the warning."""
        if not re.search(r"\bThis is [A-Z]", message):
            return None
        lookups = [t for t in trace if t["type"] == "tool"
                   and t["agent"] == "front_desk" and t["name"] == "consult"]
        if any(p.shop.normalize(t["arguments"].get("department", "")).strip()
               .replace(" ", "_") == "customer_service" for t in lookups):
            return None
        return ("Before you answer, ask customer service for this customer's details "
                "(city, orders) that may change the answer.")
    agent.review = review
    return agent


def router(departments, message, trace):
    """Exercise 8: an agent chooses the department and the specialist answers the
    customer directly, with the whole message."""
    chosen = {}

    @p.team.tool("Choose the department that should handle the customer.",
                 department=f"One of: {', '.join(departments)}")
    def choose_department(department):
        """Writes down the department the router has chosen."""
        key = p.shop.normalize(department).strip().replace(" ", "_")
        if key not in departments:
            return {"error": f"Use one of: {', '.join(departments)}."}
        chosen["department"] = key
        return {"chosen": key}

    listing = "; ".join(f"{d}: {p.WHAT_IT_DOES[d]}" for d in departments)
    agent = p.team.Agent(
        "router", f"You are the first point of contact at North Cycles. Read the "
                  f"customer's message and use choose_department to choose the "
                  f"department that should handle it. Departments: {listing}.",
        [choose_department], max_steps=3)
    yield from agent.work(message, trace)
    department = chosen.get("department", departments[0])
    specialist = p.specialist(department)
    specialist.instructions = (specialist.instructions.replace(
        "You receive questions from the store's front desk", "You serve the "
        "customers that the store's first point of contact passes to you directly,")
        + "\n\n" + p.FORMAT)
    return (yield from specialist.work(message, trace))


def run_jobs(model, name, cases, create):
    """Runs one job per case, made by create, and sums up the correct answers."""
    traces = [[] for _ in cases]
    finals = p.team.run(model, [create(c, t) for c, t in zip(cases, traces)])
    rows = [{"id": c["id"], "departments": c["departments"], "expected": c["answer"],
             "answer": f, "correct": p.shop.is_correct(f, c["answer"]),
             **p.team.cost(t)} for c, f, t in zip(cases, finals, traces)]
    print(f"  {name}: {sum(r['correct'] for r in rows)}/{len(rows)}", flush=True)
    return {"summary": p.summary(rows), "rows": rows}


def main():
    """Runs the exercises not done yet and prints their figures."""
    done = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    p.prepare()
    model = importlib.import_module("model").Model()
    every = p.shop.queries()
    small = [c for c in every if set(c["departments"]) <= set(SMALL)]
    one_full = [c for c in every if len(c["departments"]) == 1]
    several_small = [c for c in small if len(c["departments"]) > 1]
    tasks = {
        "4_only_14_tools_3_manuals": (small, lambda c, t: only_with_manuals(
            SMALL, FULL).work(c["request"], t)),
        "6_new_single": (NEW, lambda c, t: p.single_agent(FULL).work(
            c["request"], t)),
        "6_new_team_message": (NEW, lambda c, t: p.front_desk(
            FULL, t, c["request"]).work(c["request"], t)),
        "7_front_desk_that_asks": (several_small, lambda c, t: front_desk_that_asks(
            SMALL, t, c["request"]).work(c["request"], t)),
        "8_router": (one_full, lambda c, t: router(FULL, c["request"], t)),
    }
    for name, (cases, create) in tasks.items():
        if name in done:
            continue
        print(f"== {name}", flush=True)
        done[name] = run_jobs(model, name, cases, create)
        OUTPUT.write_text(json.dumps(done, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    for name, data in done.items():
        r = data["summary"]["total"]
        print(f"{name:36s} {r['correct']}/{r['queries']}  calls {r['calls']}"
              f"  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
