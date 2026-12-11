"""The chapter 3 exercise that needs the model (exercise 6): a supervisor that
assigns each task with the delegate tool, with the department in a separate
argument, like the front desk. The 20 errands, without sampling. It saves the
figures in results_exercises.json, which are the ones the solutions cite.
Usage, from the en/ folder: python data/results/chapter_3/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"


def supervisor_by_department(message, trace):
    """The supervisor without review, with one task per call and the department
    apart."""
    listing = "; ".join(f"{d}: {pc.WHAT_IT_DOES[d]}" for d in pc.DEPARTMENTS)

    @pc.team.tool(f"Assigns a task to a department and returns its result. "
                  f"Departments: {listing}.",
                  department=f"One of: {', '.join(pc.DEPARTMENTS)}",
                  task="The task, with exactly the piece of data that is needed")
    def delegate(department, task):
        """The department specialist's result for the task."""
        key = pc.shop.normalize(department).strip()
        if key not in pc.DEPARTMENTS:
            return {"error": f"Unknown department: use "
                             f"{', '.join(pc.DEPARTMENTS)}."}
        answer = yield from pc.specialist(key).work(
            pc.only_its_part(message, task), trace)
        return {"department": key,
                "result": pc.shop.final_answer(answer) or "(no result)",
                "explanation": answer or "(no answer)"}

    instructions = (
        f"You are the customer service supervisor at North Cycles. "
        f"{pc.intro()} You have no data of your own: the work is done by the "
        f"specialists of each department. This is how you work. First, split the "
        f"customer's message into tasks, one per department, and assign them all in "
        f"the same response, with one call to delegate for each. "
        f"{pc.COMBINE}{pc.FORMAT}")
    return pc.team.Agent("supervisor", instructions,
                         [delegate] + pc.shop.COMMON, max_steps=10)


RUNS = {"supervisor by department":
        lambda m, t: supervisor_by_department(m, t).work(m, t)}


def main():
    """Runs the exercise and prints its figures."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    done = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    errands = pc.shop.queries("errands.json")
    for name, form in RUNS.items():
        if name in done:
            continue
        pc.FORMS[name] = form
        rows = pc.run_all(model, name, errands)
        done[name] = {"summary": pc.summary(rows), "rows": rows}
        FILE.write_text(json.dumps(done, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    for name, data in done.items():
        s = data["summary"]["errands"]
        print(f"{name:30s} errands {s['correct']}/{s['cases']}  calls "
              f"{s['calls']}  rounds {s['rounds']}  tokens {s['tokens']}")


if __name__ == "__main__":
    main()
