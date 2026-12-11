"""GPU exercises of chapter 6. They save their figures in results_exercises.json,
which are the ones the solutions cite.

Exercise 5: the swarm with chunks of 5 and of 20 reviews.
Exercise 6: a swarm in which each reader counts the complaints in its chunk, instead
of labeling them, and the program adds up the counts.
Usage, from en/: python data/results/chapter_6/exercises.py
"""
import importlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import practice as pc  # noqa: E402


def counter():
    """A reader that doesn't label: it counts the complaints in its chunk by topic."""
    return pc.team.Agent(
        "counter",
        "You read customer reviews of North Cycles, a bike store. "
        f"{pc.TOPICS_EXPLAINED} Reply only with a JSON with the number of reviews "
        "that complain about each topic: delivery, assembly, repairs, service and "
        "price.",
        max_steps=1)


def counting_swarm(all_reviews, trace, size=10):
    """Each reader counts its chunk (map) and the program adds up the counts
    (reduce)."""
    texts = yield from pc.team.in_parallel(
        [counter().work(pc.as_text(c), trace) for c in pc.chunks(all_reviews, size)])
    total = Counter()
    for text in texts:
        try:
            counts = json.loads(re.search(r"\{.*\}", text, re.S).group())
            total.update({t: int(counts.get(t, 0)) for t in pc.TOPICS})
        except (AttributeError, ValueError, TypeError):
            pass                          # an unreadable chunk adds nothing
    return {"complaints": {t: total[t] for t in pc.TOPICS}, "products": []}, {}


def main(file=HERE / "results_exercises.json"):
    """Runs the three forms of exercises 5 and 6 and saves their rows."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    all_reviews = pc.reviews()
    pc.FORMS.update({"swarm, chunks of 5": lambda r, t: pc.swarm(r, t, 5),
                     "swarm, chunks of 20": lambda r, t: pc.swarm(r, t, 20),
                     "swarm that counts": counting_swarm})
    results = {}
    for form in ("swarm, chunks of 5", "swarm, chunks of 20",
                 "swarm that counts"):
        start = time.time()
        results[form] = pc.run_all(model, form, all_reviews)
        print(f"{form}: {time.time() - start:.0f} s", flush=True)
    Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                          encoding="utf-8")


if __name__ == "__main__":
    main()
