"""Earlier versions of chapter 4, which the chapter and solution 4 cite but
practice.py no longer runs.

- "· badly written gate": the first version of the criteria. The gate only
  accepted a label at the very start of a line (after "-" or "*"), so "**rush**:"
  or "rule rush:" did not count, and the conditions were asked for in the form
  "rule: yes or no, and why", without an example. It affects the procedure and
  the three roles, without sampling.
- "procedure · short sentence": the first procedure, with fewer instructions than
  the three roles: it did not say how to count the deadlines nor that labor goes
  job by job, and it did not ask to look up the history or to copy the dates.
  With practice.py's gate and conditions, without sampling and with seeds 1, 2
  and 3; in the badly written gate it already had this short sentence.

The results go to chapter_04/results.json, next to the others; keys already
saved are skipped.
Usage, from the en/ folder: python data/results/chapter_4/earlier_versions.py"""
import importlib
import json
import sys
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results.json"
RUNS = [("procedure · badly written gate", None),
        ("three roles · badly written gate", None),
        ("procedure · short sentence", None),
        ("procedure · short sentence", 1),
        ("procedure · short sentence", 2),
        ("procedure · short sentence", 3)]

FIRST_CONDITIONS = ('Write one line per rule, in the form "rule: yes or no, and '
                    'why", for these rules: ' + "; ".join(pc.RULES) + ".")


# --- The badly written gate --------------------------------------------------

def first_missing(text, labels):
    """The labels that do not appear at the start of a line "label: …"."""
    lines = [pc.shop.normalize(line).strip(" -*") for line in text.splitlines()]
    return [e for e in labels
            if not any(line.startswith(pc.shop.normalize(e) + ":")
                       for line in lines)]


def first_require(labels, what, with_answer=False):
    """practice.require with first_missing."""
    def review(answer, trace):
        """None if nothing is missing; otherwise, the warning for the agent."""
        lacking = first_missing(answer, labels)
        if with_answer and "ANSWER:" not in answer:
            lacking.append("ANSWER")
        if lacking:
            return (f"Lines missing in {what}: {', '.join(lacking)}. Write a "
                    f'"name: value" line for each one.')
        return None
    return review


def first_version(agent, review):
    """An agent of practice.py with the first conditions text and the first
    gate."""
    agent.instructions = agent.instructions.replace(pc.CONDITIONS, FIRST_CONDITIONS)
    agent.review = review
    return agent


def first_three_roles(message, trace):
    """practice.three_roles with the badly written gate. The estimator's gate only
    asks for the ANSWER line, which was the same then."""
    intake = first_version(pc.intake(), first_require(pc.FIELDS, "the card"))
    conditions = first_version(pc.conditions(),
                               first_require(pc.RULES, "the conditions"))
    card = yield from intake.work(f'Customer message: "{message}"', trace)
    rules = yield from conditions.work(f"Intake card:\n{card}", trace)
    return (yield from pc.estimator().work(
        f'Customer message: "{message}"\n\nIntake card:\n{card}\n\n'
        f"Conditions that apply:\n{rules}", trace))


# --- The procedure with the short sentence -----------------------------------

def short_procedure(conditions=pc.CONDITIONS, require=pc.require):
    """The first procedure: the three steps in a short sentence each. conditions
    and require are the conditions text and the gate it is given."""
    return pc.team.Agent(
        "repair_shop",
        f"You are the repair shop specialist at North Cycles. {pc.intro()} You give "
        f"customers estimates with your tools and your manual. You work in three "
        f"steps and write all of them in your answer. First, the intake card with "
        f"the customer's details. {pc.CARD} Second, the conditions. {conditions} "
        f"Third, the estimate, with one line per item, added up with calculate. "
        f"{pc.FORMAT}\n\n{pc.shop.manual('repair_shop')}",
        pc.shop.tools_of(["repair_shop"]), max_steps=12,
        review=require(pc.FIELDS + pc.RULES, "your answer", with_answer=True))


FORMS = {"procedure · badly written gate":
         lambda m, t: short_procedure(FIRST_CONDITIONS, first_require).work(m, t),
         "three roles · badly written gate": first_three_roles,
         "procedure · short sentence": lambda m, t: short_procedure().work(m, t)}


def main(file=FILE):
    """Runs each earlier version not yet saved and prints its figures."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = pc.shop.queries("estimates.json")
    pc.FORMS.update(FORMS)
    for form, seed in RUNS:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        rows = pc.run_all(model, form, cases,
                          temperature=0.0 if seed is None else 0.7, seed=seed)
        results[key] = {"summary": pc.summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for form, seed in RUNS:
        key = form if seed is None else f"{form} · seed {seed}"
        r = results[key]["summary"]
        print(f"{key:40s} {r['correct']}/{r['cases']}  with rules "
              f"{r['with_rules']}/{r['cases_with_rules']}  calls {r['calls']}  "
              f"tokens {r['tokens']}  failures {r['failures']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
