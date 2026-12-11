"""The exercises of chapter 2 that need the model: the protocol with the cards
without examples (exercise 6) and the departments' limits with a single field
(exercise 7). The 61 queries, with seed 1. Saves the figures in
results_exercises.json, which are the ones the solutions cite.
Usage, from the en/ folder: python data/results/chapter_2/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"
RUNS = {
    "protocol with cards without examples":
        lambda m, t: pc.protocol_front_desk(m, t, with_examples=False),
    "limits: needs only":
        lambda m, t: pc.free_front_desk(m, t, with_limits=True, fields=("needs",)),
    "limits: does-not-do only":
        lambda m, t: pc.free_front_desk(m, t, with_limits=True,
                                        fields=("does_not_do",)),
}


def main():
    """Runs each exercise not yet saved and prints the figures of all of them."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    done = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    cases = pc.shop.queries()
    for name, form in RUNS.items():
        if name in done:
            continue
        pc.FORMS[name] = form
        rows = pc.run_all(model, name, cases, temperature=0.7, seed=1)
        done[name] = {"summary": pc.summary(rows), "rows": rows}
        FILE.write_text(json.dumps(done, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    for name, data in done.items():
        r = data["summary"]["total"]
        print(f"{name:40s} {r['correct']}/{r['queries']}  needed "
              f"{r['all_needed']}  unneeded {r['unneeded']}  "
              f"tokens {r['tokens']}")


if __name__ == "__main__":
    main()
