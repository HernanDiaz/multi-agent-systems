"""The exercises of chapter 5 that need the model: the traces of the debates in
which only one was right (exercise 3), a breakdown that doesn't lose jobs
(exercise 5), a vote with a higher temperature (exercise 6) and a judge with the
proposals of the specialist without a breakdown (exercise 7). It saves the figures
in results_exercises.json, which are the ones the solutions cite.
Usage, from the en/ folder: python data/results/chapter_5/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"
FULL_BREAKDOWN = ("Write out the breakdown: one line for each part and another for "
                  "the labor of each job, with the quantity (for example, two "
                  "brakes) and the rule from the manual that you apply. ")
RUNS = {
    "single · full breakdown · no sampling":
        (lambda m, t: pc.single(m, t, breakdown=FULL_BREAKDOWN), None, 0.0),
    "single · full breakdown · seed 1":
        (lambda m, t: pc.single(m, t, breakdown=FULL_BREAKDOWN), 1, pc.TEMPERATURE),
    "vote of 3 · no breakdown · temperature 1.0 · seed 1":
        (lambda m, t: pc.vote(m, t, 3, breakdown=""), 1, 1.0),
    "judge · no breakdown · seed 1":
        (lambda m, t: pc.judge(m, t, breakdown=""), 1, pc.TEMPERATURE),
}


def only_one_correct(chapter_results, key):
    """The estimates in which only one specialist was right in the first round."""
    rows = chapter_results[key]["rows"]
    return [r["id"] for r in rows
            if sum(a is not None and pc.shop.is_correct(f"ANSWER: {a}", r["expected"])
                   for a in r["amounts"]) == 1]


def debates_with_trace(model, cases, seed=1):
    """The debate without a breakdown, keeping what each agent answers in each
    round."""
    traces = [[] for _ in cases]
    finals = pc.team.run(
        model, [pc.debate(c["request"], t, breakdown="")
                for c, t in zip(cases, traces)],
        temperature=pc.TEMPERATURE, seed=seed)
    return [{"id": c["id"], "expected": c["answer"], "answer": final,
             "correct": pc.shop.is_correct(final, c["answer"]),
             "answers": [{"agent": t["agent"], "text": t["text"]} for t in trace
                         if t["type"] == "response" and "<tool_call>" not in t["text"]]}
            for c, final, trace in zip(cases, finals, traces)]


def main():
    """Runs the four exercise forms and the debates with trace, skipping what is
    already saved."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    cases = pc.shop.queries("estimates.json")
    results = (json.loads(FILE.read_text(encoding="utf-8"))
               if FILE.exists() else {})
    for key, (form, seed, temperature) in RUNS.items():
        if key in results:
            continue
        rows = pc.run_all(model, key, cases, seed, temperature, {key: form})
        results[key] = {"summary": pc.summary(rows), "rows": rows}
        FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    if "debates with trace" not in results:
        chapter = json.loads((Path(__file__).parent / "results.json")
                             .read_text(encoding="utf-8"))
        ids = only_one_correct(chapter, "all-to-all debate · no breakdown · seed 1")
        results["debates with trace"] = debates_with_trace(
            model, [c for c in cases if c["id"] in ids])
        FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    for key, data in results.items():
        if key == "debates with trace":
            print(key, sum(d["correct"] for d in data), "of", len(data))
            continue
        r = data["summary"]
        print(f"{key:58s} {r['correct']}/{r['cases']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
