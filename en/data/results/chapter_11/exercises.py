"""Exercise 5 of chapter 11, the one that needs the model: the checker of the
blocked specialists, but looking only at the last answer of each department, with
seed 1 and the queries on which "blockages only" warned with some seed. It saves
the figures in results_exercises.json, which are the ones the solutions cite.
Usage, from the en/ folder: python data/results/chapter_11/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

HERE = Path(__file__).parent
FILE = HERE / "results_exercises.json"
FORM = "5 last answer"


def blocked_at_end(trace):
    """The departments whose last answer says that a piece of data is missing."""
    last = {d: r for d, _, r in pc.lookups(trace)}
    return [d for d, r in last.items()
            if pc.BLOCKED.search(r) or r.strip() in ("", "(no answer)")]


def checker_at_end(departments, manuals):
    """Like pc.checker with blockages_only, but with blocked_at_end."""
    def review(text, trace):
        """None to accept the answer, or the text of the warning."""
        if any(p["agent"] == pc.FRONT_DESK and p["type"] == "warning" for p in trace):
            return None
        return " ".join(f"{d} said it was missing a piece of data: find it with "
                        f"another department and ask {d} again with it."
                        for d in blocked_at_end(trace)) or None
    return review


def warned():
    """The queries on which "blockages only" warned with any of the three seeds."""
    saved = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    return sorted({r["id"] for s in (1, 2, 3)
                   for r in saved[f"blockages only · seed {s}"]["rows"]
                   if r["warning"]})


def main():
    """Runs the exercise if it is not saved yet and prints its summary."""
    pc.prepare()
    pc.FORMS[FORM] = checker_at_end
    results = (json.loads(FILE.read_text(encoding="utf-8"))
               if FILE.exists() else {})
    if FORM not in results:
        model = importlib.import_module("model").Model()
        ids = warned()
        cases = [c for c in pc.shop.queries() if c["id"] in ids]
        rows = pc.run_all(model, FORM, cases, seed=1)
        results[FORM] = {"summary": pc.summary(rows), "rows": rows}
        FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(FORM, json.dumps(results[FORM]["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
