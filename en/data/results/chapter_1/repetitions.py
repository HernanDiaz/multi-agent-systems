"""Repeats with sampling the key comparisons of chapter 1: the single agent against
the team that forwards the message, in both stores, with three seeds.

Usage, from the en/ folder: python data/results/chapter_1/repetitions.py
Results: chapter_01/results_repetitions.json (without the traces).
"""
import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import practice as p  # noqa: E402

OUTPUT = HERE / "results_repetitions.json"
TEMPERATURE = 0.7      # the one recommended for the model, with top_p 0.8 and top_k 20
SEEDS = [1, 2, 3]
FORMS = ["single agent", "team with the message"]


def main():
    """Runs the repetitions not done yet and prints their figures."""
    done = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    p.prepare()
    model = importlib.import_module("model").Model()
    for name, departments in p.STORES.items():
        cases = [c for c in p.shop.queries()
                 if set(c["departments"]) <= set(departments)]
        for seed in SEEDS:
            for form in FORMS:
                key = f"{name} · {form} · seed {seed}"
                if key in done:
                    continue
                print(f"== {key}", flush=True)
                rows = p.run_all(model, form, departments, cases, TEMPERATURE, seed)
                done[key] = {"summary": p.summary(rows),
                             "rows": [{k: v for k, v in r.items() if k != "trace"}
                                      for r in rows]}
                OUTPUT.write_text(json.dumps(done, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    for key, data in done.items():
        r = data["summary"]["total"]
        print(f"{key:44s} {r['correct']}/{r['queries']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
