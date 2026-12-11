"""The exercises of chapter 4 that need the model. Exercise 6: the three roles,
with the period of the free tune-up computed by the program and added to the card
before the conditions role reads it. Exercise 7: the three roles, with the section
on the free tune-up also in view of the one who calculates. The 30 estimates,
without sampling.
It saves the figures in results_exercises.json, which are the ones the solutions
cite. Usage, from the en/ folder: python data/results/chapter_4/exercises.py"""
import calendar
import datetime
import importlib
import json
import re
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"


def six_months_after(day):
    """The same day six months later (or the last day of that month)."""
    month = day.month + 6
    year, month = day.year + (month - 1) // 12, (month - 1) % 12 + 1
    return datetime.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def with_deadline(card):
    """Adds to the card a line with the period of the free first tune-up, if there
    is a delivery date."""
    found = re.search(r"delivery date:\s*\**\s*(\d{4}-\d{2}-\d{2})", card)
    if not found:
        return card
    delivered = datetime.date.fromisoformat(found.group(1))
    end = six_months_after(delivered)
    today = datetime.date.fromisoformat(pc.shop.TODAY)
    state = "today is within the period" if today <= end else "the period has passed"
    return (f"{card}\nperiod of the free first tune-up: until "
            f"{end.isoformat()}; {state} (computed by the program)")


def three_roles_with_deadline(message, trace):
    """The chapter's three roles, with the period computed between the first and
    the second."""
    card = yield from pc.intake().work(
        f'Customer message: "{message}"', trace)
    card = with_deadline(card or "")
    rules = yield from pc.conditions().work(f"Intake card:\n{card}", trace)
    return (yield from pc.estimator().work(
        f'Customer message: "{message}"\n\nIntake card:\n{card}\n\n'
        f"Conditions that apply:\n{rules}", trace))


def three_roles_with_section_2(message, trace):
    """The chapter's three roles, with section 2 of the manual (the free tune-up
    and its discount) also in the instructions of the one who calculates."""
    card = yield from pc.intake().work(
        f'Customer message: "{message}"', trace)
    rules = yield from pc.conditions().work(f"Intake card:\n{card}", trace)
    return (yield from pc.estimator(seen=(1, 2, 4)).work(
        f'Customer message: "{message}"\n\nIntake card:\n{card}\n\n'
        f"Conditions that apply:\n{rules}", trace))


RUNS = {"three roles with deadline": three_roles_with_deadline,
        "three roles with section 2": three_roles_with_section_2}


def main():
    """Runs both exercises (skipping what is already saved) and prints a summary."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    done = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    cases = pc.shop.queries("estimates.json")
    for name, form in RUNS.items():
        if name in done:
            continue
        pc.FORMS[name] = form
        rows = pc.run_all(model, name, cases)
        done[name] = {"summary": pc.summary(rows), "rows": rows}
        FILE.write_text(json.dumps(done, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    for name, data in done.items():
        r = data["summary"]
        print(f"{name:26s} {r['correct']}/{r['cases']}  with rules "
              f"{r['with_rules']}/{r['cases_with_rules']}  calls {r['calls']}  "
              f"tokens {r['tokens']}  failures {r['failures']}")


if __name__ == "__main__":
    main()
