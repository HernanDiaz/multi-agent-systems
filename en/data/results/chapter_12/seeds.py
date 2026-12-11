"""The forms the chapter compares with three seeds, with sampling (temperature
0.7): the single agent, the team with tester and reviewer and the team with the
changes in view. They are saved in the same results.json, with the seed in the key,
and they resume if cut short.
Usage, from the en/ folder: python data/results/chapter_12/seeds.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results.json"


def main():
    """The three forms with seeds 1, 2 and 3, skipping the runs already complete."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = json.loads(FILE.read_text(encoding="utf-8"))
    for seed in (1, 2, 3):
        for form in (
                "one agent", "with tester and reviewer", "with the changes in view"):
            key = f"{form} · seed {seed}"
            if len(results.get(key, {}).get("rows", {})) < len(pc.TASKS):
                pc.run_all(model, form, results, key, FILE, temperature=0.7,
                           seed=seed)
                FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                encoding="utf-8")


if __name__ == "__main__":
    main()
