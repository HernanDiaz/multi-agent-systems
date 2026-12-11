"""Chapter 11: coordination failures and evaluation. First, without the model, we
dissect the saved traces of the team of chapter 1: which failures are coordination
failures and which belong to a single agent, and what a rule-based checker sees of
them. Then, with the model, the checker reviews the front desk's answer live
before accepting it."""
import collections
import functools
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
team = shop = None                          # the shared modules, after prepare()
TEMPERATURE = 0.7
DEPARTMENTS = ["sales", "customer_service", "repair_shop", "rentals", "business"]


def prepare():
    """The store's data and the book's shared modules. If they are not there (in
    Colab), they are downloaded from the book's repository."""
    global team, shop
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
    shop = importlib.import_module("shop")


def saved_traces(name):
    """A file of data/traces/, written by the programs of chapters 1 and 5."""
    return json.loads((ROOT / "data" / "traces" / name).read_text(encoding="utf-8"))


# --- The checker ---------------------------------------------------------------

FRONT_DESK = "front_desk"
# A specialist saying it can't answer because something is missing.
BLOCKED = re.compile(
    r"(can[’']t|cannot|unable to|not possible to) "
    r"(calculate|determine|confirm|know|answer)|"
    r"(don[’']t|do not) have (the |that |enough )?(information|data|access)|"
    r"missing (a|the|some) (piece of )?(data|information)|"
    r"I need (you to|to know)|"
    r"(could|can) you (tell|provide|confirm|give)", re.IGNORECASE)
# Words of the message that point to each department, taken from what each one
# handles.
CLUES = {"sales": r"price|cost|ship|installment|stock|units|restock|buy",
         "customer_service": r"NC-\d|return|warrant|paid|exchange|status",
         "repair_shop": r"tune-up|repair|shop|flat|inner tube|tire|brake|"
                        r"battery|diagnos|labor",
         "rentals": r"rent|deposit|guided ride|insurance",
         "business": r"compan|business|fleet|leas|maintenance plan|monthly payment"}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def numbers(text):
    """The numbers in a text, as floats (1,159 and 1159 count the same)."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)   # thousands commas
    return {float(n) for n in NUMBER.findall(text)}


def final_of(text):
    """What follows "ANSWER:" on the last line that has it, or None."""
    lines = [l for l in text.splitlines() if "ANSWER:" in l.upper()]
    return lines[-1].split(":", 1)[1].strip(" *") if lines else None


def lookups(trace):
    """The front desk's questions: (department, question, answer)."""
    return [(p["arguments"].get("department", "").strip().lower().replace(" ", "_"),
             p["arguments"].get("question", ""),
             p["result"].get("answer", "") if isinstance(p["result"], dict) else "")
            for p in trace if p["agent"] == FRONT_DESK and p["type"] == "tool"
            and p["name"] == "consult"]


def message_of(trace):
    """The customer's message: the front desk's first task."""
    return next(p["text"] for p in trace
                if p["agent"] == FRONT_DESK and p["type"] == "task")


def not_asked(trace, departments):
    """The departments the message points to and that nobody has asked."""
    asked = {d for d, _, _ in lookups(trace)}
    return [d for d in departments
            if re.search(CLUES[d], message_of(trace), re.IGNORECASE)
            and d not in asked]


def blocked(trace):
    """The departments that answered that a piece of data was missing."""
    return [d for d, _, r in lookups(trace)
            if BLOCKED.search(r) or r.strip() in ("", "(no answer)")]


def unsourced(trace, final, manuals):
    """The final answer if it is a figure or a date that comes neither from the
    message, nor from the manuals, nor from any tool (the specialists' answers
    don't count: they are model text); otherwise, None."""
    answer = final_of(final or "")
    if not answer:
        return None
    texts = [manuals, message_of(trace)] + [
        json.dumps(p["result"], ensure_ascii=False) for p in trace
        if p["type"] == "tool" and p["name"] != "consult"]
    source = "\n".join(texts)
    date = DATE.search(answer)
    if date:
        return None if date.group() in source else date.group()
    number = numbers(answer)
    return answer if number and not number & numbers(source) else None


def warnings(trace, final, departments, manuals):
    """What the checker sees in a trace: pairs (type, detail)."""
    found = [("department not asked", d) for d in not_asked(trace, departments)]
    found += [("blocked specialist", d) for d in blocked(trace)]
    figure = unsourced(trace, final, manuals)
    if figure:
        found.append(("unsourced answer", figure))
    return found


def checker(departments, manuals, blockages_only=False):
    """A review function for the front desk (see team.Agent): it looks at its final
    answer and, if it finds something, sends back a warning so that it keeps
    working. It warns only once per query, so that the cost doesn't soar. With
    blockages_only, it uses only the rule of the blocked specialists."""
    def review(text, trace):
        """None to accept the answer, or the text of the warning."""
        if any(p["agent"] == FRONT_DESK and p["type"] == "warning" for p in trace):
            return None
        parts = [f"The customer's message touches on a {d} matter and you haven't "
                 f"asked them: ask them before you answer."
                 for d in not_asked(trace, departments)
                 if not blockages_only]
        parts += [f"{d} said it was missing a piece of data: find it with another "
                  f"department and ask {d} again with it." for d in blocked(trace)]
        figure = None if blockages_only else unsourced(trace, text, manuals)
        if figure:
            parts.append(f"Your answer ({figure}) doesn't come from any tool or any "
                         f"manual: check where it comes from and do the arithmetic "
                         f"with calculate.")
        return " ".join(parts) or None
    return review


# --- The dissection of the saved traces ----------------------------------------

def dissection():
    """Without the model: the causes of the team's failures in chapter 1 (labeled
    by hand) and what the checker sees in all its traces."""
    traces = saved_traces("team_chapter1.json")
    labels = {(e["form"], e["id"]): e for e in saved_traces("labels_chapter1.json")}
    manuals = "\n".join(shop.manual(d) for d in DEPARTMENTS)
    output = {}
    for form, rows in traces.items():
        causes, seen = collections.Counter(), collections.Counter()
        fires = collections.Counter()
        for row in rows:
            found = warnings(row["trace"], row["answer"], DEPARTMENTS, manuals)
            group = "right" if row["correct"] else "wrong"
            fires[f"{group} · {'with warning' if found else 'without warning'}"] += 1
            for kind in {t for t, _ in found}:
                seen[f"{kind} · {group}"] += 1
            if not row["correct"]:
                cause = labels[form, row["id"]]["cause"]
                causes[cause] += 1
                seen[f"cause {cause} · {'seen' if found else 'not seen'}"] += 1
        output[form] = {"causes": dict(causes), "fires": dict(fires),
                        "seen": dict(seen)}
    return output


def groupthink():
    """Without the model: in the debates of chapter 5, when all three are wrong in
    the first round, how often they are wrong with the same figure."""
    debates = saved_traces("debates_chapter5.json")
    output = {}
    for form in ("vote of 3", "all-to-all debate"):
        count = collections.Counter()
        for seed in (1, 2, 3):
            for row in debates[f"{form} · seed {seed}"]:
                figures = [round(i, 2) for i in row["amounts"][:3] if i is not None]
                right = sum(abs(c - row["expected"]) < 0.011 for c in figures)
                count[f"{right} of 3 right · "
                      f"{'correct' if row['correct'] else 'fails'}"] += 1
                if right == 0:
                    same = max(collections.Counter(figures).values(), default=0)
                    count[f"all wrong · {same} with the same figure"] += 1
        output[form] = dict(count)
    return output


# --- The team of chapter 1, with or without the checker ------------------------

FORMAT = ('Always end your answer with a last line "ANSWER: …" containing only '
          'what was asked: an amount in dollars (just the number), a date as '
          'YYYY-MM-DD, "yes" or "no", or the word asked for.')
WHAT_IT_DOES = {"sales": "catalog, prices, stock, shipping and payments",
                "customer_service": "customers (city, details), orders, returns, "
                                    "exchanges and warranty",
                "repair_shop": "tune-ups, repairs, repair prices, history and schedule",
                "rentals": "bike rentals, deposits, insurance and guided rides",
                "business": "fleet purchases, leasing and maintenance for businesses"}


def intro():
    """The store and today's date, at the start of every agent's instructions."""
    return (f"North Cycles is a bike store in Portland, Oregon. Today is "
            f"{shop.TODAY_TEXT} ({shop.TODAY}).")


def specialist(department):
    """An agent that only knows its own department: its manual and its tools."""
    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles. "
        f"{intro()} You receive questions from the store's front desk and you "
        f"answer them with your tools and your manual. Check the data with the "
        f"tools, and use calculate and the date tools for the arithmetic. "
        f"Answer with the specific data you are asked for and with anything you "
        f"have found out that is useful.\n\n{shop.manual(department)}")
    return team.Agent(department, instructions,
                      shop.tools_of([department]), max_steps=10)


def front_desk(message, trace, review=None):
    """The front desk of chapter 1 that passes the customer's message on to every
    specialist. With review, the checker looks at its answer before accepting it."""
    specialists = {d: specialist(d) for d in DEPARTMENTS}
    listing = "; ".join(f"{d}: {WHAT_IT_DOES[d]}" for d in DEPARTMENTS)

    @team.tool(f"Asks a department of the store a question and returns its "
               f"answer. Departments: {listing}.",
               department=f"One of: {', '.join(DEPARTMENTS)}",
               question="The full question, with all the data it needs")
    def consult(department, question):
        """Sets the department's specialist to work on the question."""
        key = shop.normalize(department).strip().replace(" ", "_")
        if key not in specialists:
            return {"error": f"Unknown department: use {', '.join(DEPARTMENTS)}."}
        task = (f'Customer message, as it arrived: "{message}"\n\n'
                f"What the front desk needs to know from your department: "
                f"{question}\n\nAnswer with the complete result of your part, "
                f"with the arithmetic already done, and with any customer "
                f"details you looked up that may help the front desk.")
        answer = yield from specialists[key].work(task, trace)
        return {"department": key, "answer": answer or "(no answer)"}

    instructions = (
        f"You are the front desk at North Cycles. {intro()} You have no data of "
        f"your own: to answer a customer, you ask the departments with consult (one "
        f"or several) and combine their answers. Pass them all the customer details "
        f"they need. Use calculate and the date tools for the arithmetic. "
        f"{FORMAT}")
    return team.Agent(FRONT_DESK, instructions, [consult] + shop.COMMON,
                      max_steps=12, review=review)


# Each form, with the function that creates its checker (None: no checker).
FORMS = {"no checker": None,
         "with checker": checker,
         "blockages only": functools.partial(checker, blockages_only=True)}


def run_all(model, form, cases, seed):
    """All the queries at once. For each one it keeps, besides whether it is
    correct, whether the checker warned, about what, and what answer the front desk
    had before the warning."""
    manuals = "\n".join(shop.manual(d) for d in DEPARTMENTS)
    create = FORMS[form]
    review = create(DEPARTMENTS, manuals) if create else None
    traces = [[] for _ in cases]
    start = time.time()
    finals = team.run(model, [front_desk(c["request"], t, review).work(
                                  c["request"], t) for c, t in zip(cases, traces)],
                      temperature=TEMPERATURE, seed=seed)
    rows = []
    for c, final, trace in zip(cases, finals, traces):
        warning = next((p for p in trace if p["type"] == "warning"), None)
        before = None
        if warning:
            before = [p["text"] for p in trace[:trace.index(warning)]
                      if p["agent"] == FRONT_DESK and p["type"] == "response"][-1]
        rows.append({"id": c["id"], "departments": c["departments"],
                     "expected": c["answer"], "answer": final,
                     "correct": shop.is_correct(final, c["answer"]),
                     "warning": warning["text"] if warning else None,
                     "was_correct_before": (shop.is_correct(before, c["answer"])
                                            if warning else None),
                     **team.cost(trace), "trace": trace})
    print(f"  {form} (seed {seed}): {sum(r['correct'] for r in rows)}/"
          f"{len(rows)}, {time.time() - start:.0f} s", flush=True)
    return rows


def summary(rows):
    """Correct answers, warnings and what happened with them: fixes (wrong before
    the warning and right after it) and breakages (the other way around)."""
    warned = [r for r in rows if r["warning"]]
    return {"cases": len(rows), "correct": sum(r["correct"] for r in rows),
            "warnings": len(warned),
            "fixes": sum(r["correct"] and not r["was_correct_before"] for r in warned),
            "breakages": sum(r["was_correct_before"] and not r["correct"]
                             for r in warned),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows)}


def main(file="results.json"):
    """The dissection, and then the three forms with seeds 1, 2 and 3."""
    prepare()
    print(json.dumps(dissection(), ensure_ascii=False, indent=1, default=str))
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = shop.queries()
    for seed in (1, 2, 3):
        for form in FORMS:
            key = f"{form} · seed {seed}"
            if key in results:   # already done in another run
                continue
            rows = run_all(model, form, cases, seed)
            results[key] = {"summary": summary(rows), "rows": rows}
            Path(file).write_text(json.dumps(results, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    for key, data in results.items():
        r = data["summary"]
        print(f"{key:32s} {r['correct']}/{r['cases']}  warnings {r['warnings']}  "
              f"fixes {r['fixes']}  breakages {r['breakages']}  "
              f"tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
