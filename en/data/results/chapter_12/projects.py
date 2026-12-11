"""The projects of chapter 12 (exercises 6 and 7), with seed 3 and temperature 0.7,
the run in which the team with the changes in view solved the fewest:

- 6: the team with the changes in view, with a programmer that edits in parts
  instead of rewriting whole files (the calls that are cut off at 600 tokens). And,
  since most of the cut-off calls turn out to be tests written in one go,
  another version that tells it how to add a test without doing that.
- 7: the team with the changes in view and the budget of step 4.

It saves the figures in results_exercises.json, next to those of exercise 5, and
resumes if cut short. Usage, from the en/ folder:
python data/results/chapter_12/projects.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"
SEED = 3
IN_PARTS = ("To change a file that already exists, always use edit, with a small "
            "piece at a time; don't rewrite it whole with create_file, which is only "
            "for new, short files. If the plan includes the whole code, copy it in "
            "several small edits.")
TEST_AT_END = (
    "To add a test, never rewrite the test file: read it and use edit with old "
    "equal to its last two or three lines and new equal to those same lines "
    "followed by the new test. Add a single test in each edit, and keep it "
    "short.")


def programmer_with(bench, instruction):
    """The team's programmer, with one more instruction."""
    return pc.team.Agent(
        "programmer",
        f"You are the programmer on a team. {pc.REPOSITORY_TEXT} You get the request, "
        f"the plan and, if this is a later round, the reviewer's notes. Make the "
        f"changes, add the test in tests/ and run the tests until they pass. "
        f"{instruction} {pc.CLOSING}",
        pc.tools(bench, pc.READ_TOOLS + pc.WRITE_TOOLS + pc.TEST_TOOLS), max_steps=24,
        memory=pc.MEMORY)


def team_with(instruction, task, workspace, bench, trace, rounds=3):
    """The team with the changes in view of step 5, with the new programmer."""
    plan = yield from pc.planner(bench).work(pc.brief(task), trace)
    notes = ""
    for n in range(1, rounds + 1):
        answer = yield from programmer_with(bench, instruction).work(
            f"{pc.brief(task)}\n\nPlan:\n{plan}{notes}", trace)
        changed, view = pc.in_view(workspace, bench)
        if not changed:
            decision = "SENT BACK: you haven't changed any file."
        else:
            report = yield from pc.tester(bench, workspace).work(
                f"{pc.brief(task)}\n\nThe programmer says:\n{answer}{view}", trace)
            decision = yield from pc.reviewer(bench, workspace).work(
                f"{pc.brief(task)}\n\nThe tester's report:\n{report}{view}", trace)
        trace.append({"agent": "team", "type": "round", "round": n,
                      "approved": pc.approved(decision)})
        if pc.approved(decision):
            return answer
        notes = (f"\n\nThis is round {n + 1}. The reviewer sent it back with these "
                 f"notes:\n{decision}\n\nThe code is as you left it.")
    return "NOT DONE: the reviewer sent it back in every round."


def with_budget(task, workspace, bench, trace):
    """The team with the changes in view and the budget of step 4."""
    return (yield from pc.with_review(task, workspace, bench, trace,
                                      budget=pc.BUDGET, show=True))


def main():
    """Runs the three forms with seed 3, skipping those already complete."""
    pc.prepare()
    pc.FORMS["6 edit in parts"] = lambda t, w, b, tr: team_with(
        IN_PARTS, t, w, b, tr)
    pc.FORMS["6 test at the end"] = lambda t, w, b, tr: team_with(
        TEST_AT_END, t, w, b, tr)
    pc.FORMS["7 view with budget"] = with_budget
    model = importlib.import_module("model").Model()
    results = json.loads(FILE.read_text(encoding="utf-8"))
    for form in ("6 edit in parts", "7 view with budget", "6 test at the end"):
        key = f"{form} · seed {SEED}"
        if len(results.get(key, {}).get("rows", {})) < len(pc.TASKS):
            pc.run_all(model, form, results, key, FILE, temperature=0.7,
                       seed=SEED)
            FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                            encoding="utf-8")


if __name__ == "__main__":
    main()
