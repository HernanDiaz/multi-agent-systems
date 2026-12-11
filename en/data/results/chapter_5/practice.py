"""Chapter 5: debate and voting. Several independent answers to the same repair
shop estimate, and three ways of settling on one: voting, debating or letting a
judge decide."""
import importlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()                           # where data/ and shared/ are
REPOSITORY = ("https://github.com/HernanDiaz/multi-agent-systems/"
              "archive/refs/heads/main.zip")
team = shop = None                          # the shared modules, after prepare()
TEMPERATURE = 0.7                           # so that the answers differ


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


FORMAT = ('Always end your answer with a last line "ANSWER: …" containing only '
          "the amount in dollars (just the number).")


ESTIMATE = "You give estimates with your tools and your manual."
JUDGE = ("You are the judge: you receive several proposed estimates for the same "
         "customer and decide which one is right, checking every line against the "
         "manual and the price list. If none is, work out the estimate yourself.")


BREAKDOWN = ("Write out the breakdown: one line per item, with the rule from the "
             "manual that you apply. ")


def repair_shop(name="repair_shop", role=ESTIMATE, breakdown=BREAKDOWN):
    """The repair shop specialist: its manual and its tools. "breakdown" is what
    it is asked about how to write the calculation ("" to ask nothing). The role
    says what it does: give estimates or judge the proposals of others."""
    return team.Agent(
        name,
        f"You are a specialist in the repair shop of North Cycles, a bike store in "
        f"Portland, Oregon. Today is {shop.TODAY_TEXT} ({shop.TODAY}). {role} Check "
        f"the details with the tools and use calculate and the date tools for "
        f"the arithmetic. {breakdown}{FORMAT}\n\n"
        f"{shop.manual('repair_shop')}",
        shop.tools_of(["repair_shop"]), max_steps=10)


def amount(text):
    """The amount on the last ANSWER line, or None."""
    return shop.read_number(shop.final_answer(text or "") or "")


def majority(texts):
    """The most repeated answer (by amount). With a tie, the first one."""
    amounts = [amount(t) for t in texts]
    valid = [round(a, 2) for a in amounts if a is not None]
    if not valid:
        return texts[0]
    winner = Counter(valid).most_common(1)[0][0]
    return f"ANSWER: {winner}"


# --- The ways of deciding -----------------------------------------------------

def single(message, trace, breakdown=BREAKDOWN):
    """A single answer."""
    return (yield from repair_shop(breakdown=breakdown).work(message, trace))


def vote(message, trace, n=5, breakdown=BREAKDOWN):
    """n independent answers, and the majority wins."""
    texts = yield from team.in_parallel(
        [repair_shop(f"repair_shop {i + 1}", breakdown=breakdown).work(message, trace)
         for i in range(n)])
    return majority(texts)


def to_debate(message, own, others):
    """The task of the second round of a debate."""
    theirs = "\n\n".join(f"A colleague's answer:\n{o}" for o in others)
    return (f'Customer message: "{message}"\n\nYour previous answer:\n{own}\n\n'
            f"{theirs}\n\nCompare the breakdowns line by line with the manual and "
            f"the price list. If a colleague is right about something, correct "
            f"yourself; if not, keep your calculation. Give your final estimate.")


def debate(message, trace, n=3, rounds=2, topology="all", breakdown=BREAKDOWN):
    """n agents answer separately and then, in each round, read the answers of
    others and correct their own. topology: "all" (each one reads all the others)
    or "chain" (each one reads only the previous one). At the end they vote."""
    texts = yield from team.in_parallel(
        [repair_shop(f"repair_shop {i + 1}", breakdown=breakdown).work(message, trace)
         for i in range(n)])
    for round_ in range(2, rounds + 1):
        if topology == "all":
            reads = [[j for j in range(n) if j != i] for i in range(n)]
        else:
            reads = [[(i - 1) % n] for i in range(n)]
        texts = yield from team.in_parallel(
            [repair_shop(f"repair_shop {i + 1}, round {round_}", breakdown=breakdown)
             .work(to_debate(message, texts[i], [texts[j] for j in reads[i]]), trace)
             for i in range(n)])
    return majority(texts)


def judge(message, trace, n=3, breakdown=BREAKDOWN):
    """n independent answers and a judge, who reads them with the manual and the
    price list and gives the final answer."""
    texts = yield from team.in_parallel(
        [repair_shop(f"repair_shop {i + 1}", breakdown=breakdown).work(message, trace)
         for i in range(n)])
    proposals = "\n\n".join(f"Proposal {i + 1}:\n{t}" for i, t in enumerate(texts))
    return (yield from repair_shop("judge", JUDGE, breakdown).work(
        f'Customer message: "{message}"\n\n{proposals}', trace))


FORMS = {"single": single,
         "vote of 3": lambda m, t: vote(m, t, 3),
         "vote of 5": vote,
         "all-to-all debate": debate,
         "chain debate": lambda m, t: debate(m, t, topology="chain"),
         "judge": judge}
# The same forms with the specialist of chapter 4, who doesn't write the breakdown.
NO_BREAKDOWN = {"single": lambda m, t: single(m, t, breakdown=""),
                "vote of 3": lambda m, t: vote(m, t, 3, breakdown=""),
                "all-to-all debate": lambda m, t: debate(m, t, breakdown="")}


# --- The experiment -----------------------------------------------------------

def run_all(model, form, cases, seed, temperature=TEMPERATURE, forms=None):
    """One form on the cases, all at once. Each row keeps the amount of every
    specialist in the first round."""
    forms = forms or FORMS
    traces = [[] for _ in cases]
    start = time.time()
    finals = team.run(model, [forms[form](c["request"], t)
                              for c, t in zip(cases, traces)],
                      temperature=temperature, seed=seed)
    rows = []
    for c, final, trace in zip(cases, finals, traces):
        first_round = [t["text"] for t in trace if t["type"] == "response"
                       and t["agent"].startswith("repair_shop")
                       and "round" not in t["agent"] and "<tool_call>" not in t["text"]]
        rows.append({"id": c["id"], "expected": c["answer"], "answer": final,
                     "correct": shop.is_correct(final, c["answer"]),
                     "amounts": [amount(t) for t in first_round],
                     **team.cost(trace)})
    print(f"  {form} (seed {seed}, temperature {temperature}): "
          f"{sum(r['correct'] for r in rows)}/{len(rows)}, "
          f"{time.time() - start:.0f} s", flush=True)
    return rows


def summary(rows):
    """Correct answers, calls per case and tokens of a run."""
    return {"cases": len(rows), "correct": sum(r["correct"] for r in rows),
            "calls": round(sum(r["calls"] for r in rows) / len(rows), 2),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows)}


TRACES = ROOT / "data" / "traces" / "debates_chapter5.json"   # read by chapter 11


def main(file="results.json", *forms):
    """The six forms with three seeds, the single answer without sampling and
    three forms without the breakdown."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = shop.queries("estimates.json")
    for seed in (1, 2, 3):
        for form in forms or FORMS:
            key = f"{form} · seed {seed}"
            if key in results:   # already done in another run
                continue
            rows = run_all(model, form, cases, seed)
            results[key] = {"summary": summary(rows), "rows": rows}
            Path(file).write_text(json.dumps(results, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    # The fair baseline for a single answer: no sampling, as in chapter 4.
    if "single · no sampling" not in results:
        rows = run_all(model, "single", cases, None, temperature=0.0)
        results["single · no sampling"] = {"summary": summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    # Without asking for the breakdown: one answer without sampling, three forms
    # with seeds.
    runs = [("single", None, 0.0)] + [(f, s, TEMPERATURE) for s in (1, 2, 3)
                                      for f in NO_BREAKDOWN]
    for form, seed, temperature in runs:
        key = (f"{form} · no breakdown · "
               + ("no sampling" if seed is None else f"seed {seed}"))
        if key in results:
            continue
        rows = run_all(model, form, cases, seed, temperature, NO_BREAKDOWN)
        results[key] = {"summary": summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for key, data in results.items():
        r = data["summary"]
        print(f"{key:44s} {r['correct']}/{r['cases']}  calls {r['calls']}  "
              f"tokens {r['tokens']}")
    # The first-round amounts of every run with a seed, for chapter 11.
    saved = {k: [{f: r[f] for f in ("id", "expected", "correct", "amounts")}
                 for r in d["rows"]] for k, d in results.items() if " · seed " in k}
    TRACES.parent.mkdir(parents=True, exist_ok=True)
    TRACES.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
