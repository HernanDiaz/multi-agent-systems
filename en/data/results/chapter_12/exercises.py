"""Exercise 5 of chapter 12, the one that needs the model: the single agent with
one more instruction, not to give up without having tried the change, on the tasks
in which the single agent of the run without sampling answered "NOT DONE" without
editing anything. It saves the figures in results_exercises.json, which are the
ones the solutions cite. Usage, from the en/ folder: python data/results/chapter_12/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

HERE = Path(__file__).parent
FILE = HERE / "results_exercises.json"
FORM = "5 without giving up"
INSIST = ('Don\'t answer "NOT DONE" without having tried the change: if you are '
          "unsure about something, make the most reasonable change according to the "
          "acceptance criteria, test it and fix it with what the tests say. You have "
          "tools to create and edit files.")


def without_giving_up(task, workspace, bench, trace):
    """The usual single agent, with the instruction to try before giving up."""
    agent = pc.team.Agent(
        "programmer",
        f"You are a programming agent. {pc.REPOSITORY_TEXT} Solve the request: find "
        f"the code, change it, add a test in tests/ and run the tests until they "
        f"pass. {INSIST} {pc.CLOSING}",
        pc.tools(bench, pc.READ_TOOLS + pc.WRITE_TOOLS + pc.TEST_TOOLS), max_steps=30,
        memory=pc.MEMORY)
    return (yield from agent.work(pc.brief(task), trace))


def given_up():
    """The tasks in which the single agent gave up without editing any file."""
    saved = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    return [t for t, r in saved["one agent"]["rows"].items()
            if not r["says_done"] and not any(
                s["type"] == "tool" and s.get("name") in pc.WRITE_TOOLS
                for s in r["trace"])]


def main():
    """Runs the exercise on the tasks given up and saves the rows."""
    pc.prepare()
    pc.FORMS[FORM] = without_giving_up
    model = importlib.import_module("model").Model()
    rows = {}
    jobs = [pc.solve(FORM, pc.rt.read_task(t), [], rows) for t in given_up()]
    pc.team.run(model, jobs, temperature=0.0)
    FILE.write_text(json.dumps({FORM: rows}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    for t, r in rows.items():
        print(t, "solved" if r["solved"] else "not solved",
              "| says done:", r["says_done"], "| files:", r["changed"])


if __name__ == "__main__":
    main()
