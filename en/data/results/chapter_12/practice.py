"""Chapter 12: project, a multi-agent software team. The 24 programming tasks of
the previous book's bank on the North Cycles repository, solved by a single agent
with its workbench and by a team built step by step: a planner, a programmer, a
tester and a reviewer, with a work queue, checkpoints to resume from and a budget
per task."""
import importlib
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path.cwd()                           # where data/ and shared/ are
REPOSITORY = ("https://github.com/HernanDiaz/multi-agent-systems/"
              "archive/refs/heads/main.zip")
team = rt = None                            # the shared modules, after prepare()
TASKS = ["T01", "T02", "T03", "T04", "T05", "T10", "T11", "T13", "T14", "T15", "T17",
         "T18", "T19", "T20"] + [f"T{n}" for n in range(21, 31)]
MEMORY = 36_000           # characters of conversation: about 10,000 tokens
BUDGET = 250_000          # tokens per task in the form with a budget


def prepare():
    """The book's data and shared modules. If they are not there (in Colab), they
    are downloaded from the book's repository."""
    global team, rt
    if not (ROOT / "shared" / "team.py").exists():
        with urllib.request.urlopen(REPOSITORY) as response:
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        for name in archive.namelist():
            relative = name.split("/", 1)[1]
            if relative.startswith(("en/data/", "en/shared/")) and name[-1] != "/":
                destination = ROOT / relative[len("en/"):]
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(archive.read(name))
    sys.path.insert(0, str(ROOT / "shared"))
    team = importlib.import_module("team")
    rt = importlib.import_module("repo_tools")


# --- The tools, on a copy of the repository ---------------------------------

READ_TOOLS = ["list_files", "read_file", "search"]
WRITE_TOOLS = ["create_file", "edit"]
TEST_TOOLS = ["run_tests", "run_command"]


def tools(bench, names):
    """The workbench tools as tools of an agent. Each one calls the previous
    book's tool, which works on the copy of the repository."""
    schemas = {s["function"]["name"]: s for s in rt.SCHEMAS}

    def make(name):
        """The agent tool that calls the workbench tool "name"."""
        def use(**arguments):
            """Calls the workbench tool with the model's arguments."""
            return bench.call(name, arguments)
        use.__name__, use.schema = name, schemas[name]
        return use
    return [make(n) for n in names]


def view_changes_of(workspace):
    """A tool to see the diff of what has been changed so far."""
    @team.tool("Shows the changes made to the repository so far, as a unified "
               "diff.")
    def view_changes():
        """The changed files and the diff, trimmed for the model."""
        changes = rt.differences(workspace.source, workspace.folder)
        return {"files": changes["changed"], "diff": rt.truncate(changes["diff"])}
    return view_changes


def brief(task):
    """The store's request, the goal, the paths and the criteria."""
    contract = task["contract"]
    criteria = "\n".join(f"- {c}" for c in contract["acceptance_criteria"])
    return (f"{task['request']}\n\nGoal: {contract['goal']}\n"
            f"Files you may change: {', '.join(contract['allowed_paths'])}\n"
            f"Don't touch: {', '.join(contract['forbidden_paths'])}\n"
            f"Acceptance criteria:\n{criteria}")


REPOSITORY_TEXT = (
    "You work on the repository of North Cycles, a bike store in Portland, Oregon: "
    "a management program in Python with several modules (orders, returns, stock, "
    "invoices, notices…), its tests in tests/ and some sample data. Work step by "
    "step, one tool at a time. Before you edit a file, read it. Don't change "
    "anything in data/ and don't delete tests that already exist.")
CLOSING = ("When you are done, answer without calling any tool, starting with "
           '"DONE:" and explaining in one or two sentences what you changed and in '
           'which files. If you can\'t finish, start with "NOT DONE:" and explain '
           "why.")


# --- The single agent --------------------------------------------------------

def one_agent(task, workspace, bench, trace):
    """The agent with its workbench: all the tools, 30 steps and a memory that
    trims what it read long ago."""
    agent = team.Agent(
        "programmer",
        f"You are a programming agent. {REPOSITORY_TEXT} Solve the request: find "
        f"the code, change it, add a test in tests/ and run the tests until they "
        f"pass. {CLOSING}",
        tools(bench, READ_TOOLS + WRITE_TOOLS + TEST_TOOLS), max_steps=30,
        memory=MEMORY)
    return (yield from agent.work(brief(task), trace))


# --- The team's roles --------------------------------------------------------

def planner(bench):
    """Reads the code without changing anything and writes the plan."""
    return team.Agent(
        "planner",
        f"You plan for a programming team. {REPOSITORY_TEXT} You don't change "
        f"anything: you read the code and write the plan for the programmer. The "
        f"plan says which files and which functions must change, what change to make "
        f"in each one, what new test to add in tests/ and how each acceptance "
        f"criterion is checked. End with the plan, without calling any tool.",
        tools(bench, READ_TOOLS), max_steps=12, memory=MEMORY)


def programmer(bench):
    """Changes the code following the plan and any notes sent back."""
    return team.Agent(
        "programmer",
        f"You are the programmer on a team. {REPOSITORY_TEXT} You get the request, "
        f"the plan and, if this is a later round, the reviewer's notes. Make the "
        f"changes, add the test in tests/ and run the tests until they pass. {CLOSING}",
        tools(bench, READ_TOOLS + WRITE_TOOLS + TEST_TOOLS), max_steps=24,
        memory=MEMORY)


def tester(bench, workspace):
    """Checks the criteria one by one, without changing anything."""
    return team.Agent(
        "tester",
        f"You are the tester on a programming team. {REPOSITORY_TEXT} You don't "
        f"change anything. Look at the changes with view_changes, run the tests and, "
        f"if needed, the allowed commands, and check each acceptance criterion. "
        f'Write one line per criterion: "MET" or "NOT MET", and the test or the '
        f"command that shows it.",
        tools(bench, READ_TOOLS + TEST_TOOLS) + [view_changes_of(workspace)],
        max_steps=12, memory=MEMORY)


def reviewer(bench, workspace):
    """Decides whether the change is accepted or goes back to the programmer."""
    return team.Agent(
        "reviewer",
        f"You are the reviewer on a programming team. {REPOSITORY_TEXT} You don't "
        f"change anything. You get the request and the tester's report; look at the "
        f"changes with view_changes. Accept only if every criterion is met, there is "
        f"a new test, the tests pass and nothing has been touched outside the "
        f'allowed paths. Answer "APPROVED" or "SENT BACK:" followed by what must be '
        f"fixed, specific and brief.",
        tools(bench, READ_TOOLS) + [view_changes_of(workspace)],
        max_steps=8, memory=MEMORY)


def approved(answer):
    """True if the reviewer's answer approves the change and does not send it back."""
    return bool(re.search(r"\bAPPROVED\b", answer or "")) and "SENT BACK" not in (
        answer or "")


# --- The team, step by step --------------------------------------------------

def with_plan(task, workspace, bench, trace):
    """Step 2: a planner and a programmer."""
    plan = yield from planner(bench).work(brief(task), trace)
    return (yield from programmer(bench).work(
        f"{brief(task)}\n\nPlan:\n{plan}", trace))


def in_view(workspace, bench):
    """The changes and the test results, written into the message instead of
    letting the agent decide whether to look at them."""
    changes = rt.differences(workspace.source, workspace.folder)
    tests = bench.call("run_tests")
    return changes["changed"], (
        f"\n\nChanged files: {', '.join(changes['changed']) or 'none'}\n"
        f"Changes:\n{rt.truncate(changes['diff'])}\n\nTests: "
        f"{tests['result']} ({tests['ran']} run)\n"
        f"{rt.truncate(tests['output'], 1500)}")


def with_review(task, workspace, bench, trace, rounds=3, budget=None,
                show=False):
    """Steps 3 and 4: the programmer works; the tester checks and the reviewer
    decides. If it is sent back, the programmer starts again with the plan and the
    notes, on the code as it left it (a checkpoint). With a budget, the team stops
    when the task has spent that many tokens. With show, the tester and the
    reviewer get the changes and the tests in the message, and if nothing has
    changed the task goes back to the programmer without asking anyone."""
    plan = yield from planner(bench).work(brief(task), trace)
    notes = ""
    for n in range(1, rounds + 1):
        answer = yield from programmer(bench).work(
            f"{brief(task)}\n\nPlan:\n{plan}{notes}", trace)
        changed, view = in_view(workspace, bench) if show else (True, "")
        if not changed:            # no changes, nothing to review
            decision = "SENT BACK: you haven't changed any file."
        else:
            report = yield from tester(bench, workspace).work(
                f"{brief(task)}\n\nThe programmer says:\n{answer}{view}", trace)
            decision = yield from reviewer(bench, workspace).work(
                f"{brief(task)}\n\nThe tester's report:\n{report}{view}", trace)
        trace.append({"agent": "team", "type": "round", "round": n,
                      "approved": approved(decision)})
        if approved(decision):
            return answer
        notes = (f"\n\nThis is round {n + 1}. The reviewer sent it back with these "
                 f"notes:\n{decision}\n\nThe code is as you left it.")
        spent = sum(t["input_tokens"] + t["output_tokens"] for t in trace
                    if t["type"] == "response")
        if budget and spent > budget:
            return "NOT DONE: the task's budget is used up."
    return "NOT DONE: the reviewer sent it back in every round."


FORMS = {"one agent": one_agent,
         "planner and programmer": with_plan,
         "with tester and reviewer": with_review,
         "with budget": lambda t, w, b, tr: with_review(
             t, w, b, tr, budget=BUDGET),
         "with the changes in view": lambda t, w, b, tr: with_review(
             t, w, b, tr, show=True)}


# --- The work queue and the evaluation ---------------------------------------

def says_done(answer):
    """True if the final answer says the task is done."""
    if not (answer or "").strip() or re.search(r"NOT\s+DONE", answer, re.I):
        return False
    return bool(re.search(r"DONE", answer))


def solve(form, task, trace, rows):
    """A job of the queue: copies the repository, lets the form work and evaluates
    the result with the hidden tests. Deletes the copy when it is done."""
    with rt.Workspace() as workspace:
        bench = rt.Tools(workspace)
        start = time.time()
        answer = yield from FORMS[form](task, workspace, bench, trace)
        evaluation = rt.evaluate_attempt(workspace, task)
    done = says_done(answer)
    rows[task["id"]] = {
        "task": task["id"], "solved": evaluation["solved"],
        "says_done": done,
        "false_done": done and not evaluation["solved"],
        "forbidden": evaluation["forbidden"], "changed": evaluation["changed"],
        "answer": answer, "seconds": round(time.time() - start),
        "rounds": sum(t["type"] == "round" for t in trace),
        **team.cost(trace), "trace": trace}


def run_all(model, form, results, key, file, temperature=0.0, seed=None):
    """The work queue: the pending tasks, eight at a time, and everything is saved
    after each batch. Those already in results[key] (from a run that was cut
    short) are not repeated: it is the checkpoint to resume from."""
    saved = results.setdefault(key, {})
    rows = saved.setdefault("rows", {})
    pending = [rt.read_task(t) for t in TASKS if t not in rows]
    start = time.time()
    jobs = [solve(form, t, [], rows) for t in pending]
    for batch in range(0, len(jobs), 8):        # saved every eight tasks
        team.run(model, jobs[batch:batch + 8], temperature=temperature,
                 seed=seed)
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    saved["seconds"] = saved.get("seconds", 0) + round(time.time() - start)
    rows_list = list(rows.values())
    saved["summary"] = {
        "solved": sum(r["solved"] for r in rows_list),
        "false_done": sum(r["false_done"] for r in rows_list),
        "says_done": sum(r["says_done"] for r in rows_list),
        "calls": sum(r["calls"] for r in rows_list),
        "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows_list),
        "seconds": saved["seconds"]}
    s = saved["summary"]
    print(f"  {form}: {s['solved']}/{len(rows_list)} solved, false done "
          f"{s['false_done']}, {s['tokens']} tokens, {s['seconds']} s", flush=True)


def main(file="results.json", seed=None):
    """The five forms on the 24 tasks. With a seed, with sampling (temperature
    0.7) and with the seed in the name of each form."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    for form in FORMS:
        key = form if seed is None else f"{form} · seed {seed}"
        if len(results.get(key, {}).get("rows", {})) == len(TASKS):
            continue                       # already done in another run
        run_all(model, form, results, key, file,
                temperature=0.0 if seed is None else 0.7,
                seed=None if seed is None else int(seed))
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for key, data in results.items():
        s = data.get("summary", {})
        print(f"{key:36s} solved {s.get('solved')}/{len(data['rows'])}  "
              f"false done {s.get('false_done')}  tokens {s.get('tokens')}  "
              f"{s.get('seconds')} s")


if __name__ == "__main__":
    main(*sys.argv[1:])
