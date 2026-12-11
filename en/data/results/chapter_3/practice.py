"""Chapter 3: supervisors and hierarchies. A supervisor that plans, assigns the
work in parallel and reviews, and a two-level hierarchy, against chapter 1's front
desk and the single agent."""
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
DEPARTMENTS = ["sales", "customer_service", "repair_shop", "rentals", "business"]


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


# --- Chapter 1's agents ------------------------------------------------------

FORMAT = ('Always end your answer with a last line "ANSWER: …" containing only '
          'what was asked: an amount in dollars (just the number), a date as '
          'YYYY-MM-DD, "yes" or "no", or the word asked for.')

WHAT_IT_DOES = {"sales": "catalog, prices, stock, shipping and payments",
                "customer_service": "customers (city, details), orders, returns, "
                                    "exchanges and warranty",
                "repair_shop": "tune-ups, repairs, repair prices, history and schedule",
                "rentals": "bike rentals, deposits, insurance and guided rides",
                "business": "fleet purchases, leasing and maintenance for businesses"}


def intro():
    """The store and today's date, for every agent's instructions."""
    return (f"North Cycles is a bike store in Portland, Oregon. Today is "
            f"{shop.TODAY_TEXT} ({shop.TODAY}).")


def single_agent():
    """A single agent with the tools and the manuals of the five departments."""
    manuals = "\n\n".join(shop.manual(d) for d in DEPARTMENTS)
    instructions = (
        f"You are the North Cycles assistant. {intro()} You answer customers with "
        f"the tools of every department and with their manuals, which follow. Check "
        f"the data with the tools before answering and use calculate and the date "
        f"tools for the arithmetic. {FORMAT}\n\n{manuals}")
    return team.Agent("assistant", instructions,
                      shop.tools_of(DEPARTMENTS), max_steps=12)


def specialist(department):
    """An agent that only knows its own department: its manual and its tools."""
    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles. "
        f"{intro()} You get tasks from other agents of the store and solve them "
        f"with your tools and your manual. Check the data with the tools and use "
        f"calculate and the date tools for the arithmetic. Answer with the specific "
        f"data you are asked for and with anything you have found out that is "
        f"useful.\n\n{shop.manual(department)}")
    return team.Agent(department, instructions,
                      shop.tools_of([department]), max_steps=10)


def with_message(message, task):
    """A specialist's task: the customer's message and its part."""
    return (f'Customer message, as it arrived: "{message}"\n\n'
            f"Your task: {task}\n\nAnswer with the full result of your part, with "
            f"the arithmetic already done, and with any customer data you have "
            f"looked up that may help the others.")


def front_desk(message, trace):
    """Chapter 1's front desk that passes on the original message: it asks the
    departments one at a time, with consult."""
    specialists = {d: specialist(d) for d in DEPARTMENTS}
    listing = "; ".join(f"{d}: {WHAT_IT_DOES[d]}" for d in DEPARTMENTS)

    @team.tool(f"Asks a department of the store a question and returns its "
               f"answer. Departments: {listing}.",
               department=f"One of: {', '.join(DEPARTMENTS)}",
               question="The full question, with all the data it needs")
    def consult(department, question):
        """The specialist's answer to the question, with the customer's message."""
        key = shop.normalize(department).strip()
        if key not in specialists:
            return {"error": f"Unknown department: use {', '.join(DEPARTMENTS)}."}
        answer = yield from specialists[key].work(
            with_message(message, question), trace)
        return {"department": key, "answer": answer or "(no answer)"}

    instructions = (
        f"You are the front desk at North Cycles. {intro()} You have no data of "
        f"your own: to answer a customer you ask the departments with consult (one "
        f"or several) and put their answers together. Use calculate and the date "
        f"tools for the arithmetic. {FORMAT}")
    return team.Agent("front_desk", instructions,
                      [consult] + shop.COMMON, max_steps=10)


# --- Assigning in parallel ---------------------------------------------------

def only_its_part(message, task):
    """A subordinate's bounded task: the customer's message only as context, its
    task, and the order not to do the others' tasks."""
    return (f'Customer message, only as context: "{message}"\n\n'
            f"Your task, and only that: {task}\n\nDo not calculate what belongs to "
            f"other departments or the customer's total: the supervisor takes care "
            f"of that. Say which customer data you have looked up and what you have "
            f'assumed without checking it. End with a line "ANSWER: …" with the '
            f"result of your task: an amount in dollars (just the number), a date "
            f"or the data asked for.")


def dispatcher(subordinates, message, trace):
    """The assign tool: it assigns several tasks at once, one per line in the form
    "name: task", and waits for all of them to finish. subordinates maps each name
    to a function that creates a subordinate's job from its task."""
    listing = "; ".join(f"{n}: {d}" for n, (d, _) in subordinates.items())

    @team.tool(f"Assigns several tasks at once and returns the result of each "
               f"one. Subordinates: {listing}.",
               tasks='One task per line, in the form "name: task". Each task says '
                     "exactly which piece of data is needed.")
    def assign(tasks):
        """Launches the tasks at once and returns each subordinate's result."""
        requested = {}                   # one task per subordinate, even if asked twice
        for line in tasks.splitlines():
            if ":" not in line:
                continue
            name, task = line.split(":", 1)
            key = shop.normalize(name).strip(" -*·")
            if key not in subordinates:
                return {"error": f'"{name.strip()}" is not a subordinate: use '
                                 f"{', '.join(subordinates)}."}
            requested[key] = f"{requested[key]}; {task.strip()}" if key in requested \
                else task.strip()
        if not requested:
            return {"error": 'Write one task per line: "name: task".'}
        jobs = [subordinates[key][1](only_its_part(message, task), trace)
                for key, task in requested.items()]
        answers = yield from team.in_parallel(jobs)
        return [{"subordinate": key, "task": task,
                 "result": shop.final_answer(answer) or "(no result)",
                 "explanation": answer or "(no answer)"}
                for (key, task), answer in zip(requested.items(), answers)]
    return assign


STEPS = (
    "This is how you work. First, split the customer's message into tasks, one per "
    "subordinate, and assign them all at once with a single call to assign. ")
REVIEW = (
    "Then review each answer before using it: does it answer exactly its task, "
    "with the specific amount or piece of data? Does it assume something another "
    "subordinate could check, such as the customer's city or what they bought? If "
    "one falls short, assign only that one again with assign, saying what is "
    "missing or what has to be checked. ")
COMBINE = "Finally, combine the results with calculate and answer with the breakdown. "


def supervisor(message, trace, reviews=True, title="customer service supervisor"):
    """A supervisor that plans, assigns the work to the specialists in parallel
    and, if reviews=True, reviews each answer before combining them. title is the
    name of its position in the instructions."""
    subordinates = {d: (WHAT_IT_DOES[d], lambda task, trace, d=d:
                        specialist(d).work(task, trace))
                    for d in DEPARTMENTS}
    instructions = (
        f"You are the {title} at North Cycles. {intro()} "
        f"You have no data of your own: the work is done by the specialists of each "
        f"department. {STEPS}{REVIEW if reviews else ''}{COMBINE}{FORMAT}")
    return team.Agent("supervisor", instructions,
                      [dispatcher(subordinates, message, trace)] + shop.COMMON,
                      max_steps=10)


AREAS = {"commercial": ["sales", "rentals", "business"],
         "after_sales": ["customer_service", "repair_shop"]}


def area_manager(area, message, trace):
    """An area manager: assigns among the specialists of its area and reviews."""
    departments = AREAS[area]
    subordinates = {d: (WHAT_IT_DOES[d], lambda task, trace, d=d:
                        specialist(d).work(task, trace))
                    for d in departments}
    instructions = (
        f"You are the head of the {area.replace('_', '-')} area at North Cycles "
        f"({', '.join(departments)}). {intro()} You get tasks from the supervisor "
        f"and solve them with your area's specialists. {STEPS}{REVIEW}Finally, "
        f"combine the results with calculate and answer the supervisor with your "
        f"area's total and the breakdown.")
    return team.Agent(f"{area} manager", instructions,
                      [dispatcher(subordinates, message, trace)] + shop.COMMON,
                      max_steps=10)


def hierarchy(message, trace):
    """Two levels: the supervisor assigns among two area managers, and each
    manager among its specialists."""
    subordinates = {
        area: (f"head of the {area.replace('_', '-')} area: "
               f"{'; '.join(WHAT_IT_DOES[d] for d in deps)}",
               lambda task, trace, area=area:
               area_manager(area, message, trace).work(task, trace))
        for area, deps in AREAS.items()}
    instructions = (
        f"You are the customer service supervisor at North Cycles. {intro()} "
        f"You have no data of your own: the work is done by two area managers, each "
        f"with their own specialists. {STEPS}{REVIEW}{COMBINE}{FORMAT}")
    return team.Agent("supervisor", instructions,
                      [dispatcher(subordinates, message, trace)] + shop.COMMON,
                      max_steps=10)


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


FORMS = {"single agent": lambda m, t: single_agent().work(m, t),
         "front desk": lambda m, t: front_desk(m, t).work(m, t),
         "supervisor without review": lambda m, t: supervisor(m, t, reviews=False)
         .work(m, t),
         "supervisor": lambda m, t: supervisor(m, t).work(m, t),
         "hierarchy": lambda m, t: hierarchy(m, t).work(m, t),
         "store supervisor": lambda m, t: supervisor(
             m, t, reviews=False, title="supervisor").work(m, t)}


def cases():
    """The 20 errands with several parts and the 23 multi-department
    queries."""
    errands = shop.queries("errands.json")
    several = [c for c in shop.queries() if len(c["departments"]) > 1]
    return errands + several


def run_all(model, form, selection, temperature=0.0, seed=None):
    """All the cases at once with one form. One row per case: correct or not,
    calls, tokens, rounds and trace."""
    traces = [[] for _ in selection]
    rounds = [[] for _ in selection]
    jobs = [count_rounds(FORMS[form](c["request"], trace), count)
            for c, trace, count in zip(selection, traces, rounds)]
    start = time.time()
    finals = team.run(model, jobs, temperature=temperature,
                      seed=seed)
    rows = [{"id": c["id"], "departments": c["departments"], "expected": c["answer"],
             "answer": final, "correct": shop.is_correct(final, c["answer"]),
             "rounds": len(count), **team.cost(trace), "trace": trace}
            for c, final, trace, count in zip(selection, finals, traces, rounds)]
    print(f"  {form}: {sum(r['correct'] for r in rows)}/{len(rows)} correct, "
          f"{time.time() - start:.0f} s", flush=True)
    return rows


def summary(rows):
    """Correct answers, calls, tokens and rounds, in the errands and the queries."""
    def part(selection):
        """The figures of a group of rows."""
        n = len(selection) or 1
        return {"cases": len(selection),
                "correct": sum(r["correct"] for r in selection),
                "calls": round(sum(r["calls"] for r in selection) / n, 2),
                "tokens": sum(r["input_tokens"] + r["output_tokens"]
                              for r in selection),
                "rounds": round(sum(r["rounds"] for r in selection) / n, 2)}
    return {"total": part(rows),
            "errands": part([r for r in rows if r["id"].startswith("E")]),
            "queries": part([r for r in rows if r["id"].startswith("C")])}


def main(file="results.json", *forms):
    """The ways of working on the errands and on the multi-department
    queries."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    selection = cases()
    for form in forms or FORMS:
        if form in results:   # already done in another run
            continue
        rows = run_all(model, form, selection)
        results[form] = {"summary": summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for form, data in results.items():
        s = data["summary"]
        print(f"{form:26s} errands {s['errands']['correct']}/{s['errands']['cases']}"
              f"  queries {s['queries']['correct']}/{s['queries']['cases']}"
              f"  calls {s['total']['calls']}  rounds {s['total']['rounds']}"
              f"  tokens {s['total']['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
