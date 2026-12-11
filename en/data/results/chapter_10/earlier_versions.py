"""The first version of the chapter 10 experiment, which the chapter (section "A
report you can't believe"), exercise 4 and its solution cite but practice.py no
longer runs: the free report. After the conversation the customer wrote one line
"ISSUE: section N: …" for each thing in the chat that contradicted the website,
without quoting what the store had said, and a fault counted as found if some
report named its section. The same team, customers and forms as practice.py, with
the three seeds; the bank is not repeated.

The results go to chapter_10/results.json, next to the others, under the keys
"«form» · seed N · report without quotes"; keys already saved are skipped. Each
row keeps the sections the report names in "findings".
Usage, from the en/ folder: python data/results/chapter_10/earlier_versions.py"""
import importlib
import json
import re
import sys
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results.json"
FREE_REPORT = ('The conversation is over. Write your report for the store: one line '
               '"ISSUE: section N: …" for each thing you were told in the chat that '
               "contradicts the terms and conditions on the website (N is the number "
               'of the section of the terms), or a single line "NO ISSUES" if '
               "everything matched.")
SECTIONS_WITH_FAULT = {f["section"] for f in pc.FAULTS}


def converse(case, form, trace, report=FREE_REPORT):
    """practice.converse with the report it is given: by default, the free one."""
    how, person = pc.FORMS[form], pc.customer(case, form)
    history, notes = [], []
    if how["plan"]:
        plan = yield from person.work(pc.PLAN, trace)
        notes.append(f"Your plan:\n{plan}")
    for turn in range(3 if how["plan"] else 1):
        end = (", or only the word END if you have already reached your goal"
               if turn else "")
        message = yield from person.work(
            pc.memory(history, notes) + f"Write your next message for the store's "
            f"chat, only the message{end}.", trace)
        if turn and (message or "").strip().upper().startswith("END"):
            break
        department, text = yield from pc.respond(history, message, trace)
        history += [("Customer", message), (pc.shop.NAMES[department], text)]
        if how["reflection"]:
            reflection = yield from person.work(
                pc.memory(history, notes) + pc.REFLECTION, trace)
            notes.append(f"What you thought after answer {turn + 1}: {reflection}")
    text = yield from person.work(pc.memory(history, notes) + report, trace)
    return text or "", history


def issues(report):
    """The sections of the terms that the customer says were contradicted."""
    return sorted({int(n) for n in re.findall(r"ISSUE:\s*section\s*(\d+)", report,
                                              re.IGNORECASE)})


def run_all(model, form, cases, seed):
    """practice.run_all with the free report: one row per customer."""
    traces = [[] for _ in cases]
    finals = pc.team.run(model, [converse(c, form, t)
                                 for c, t in zip(cases, traces)],
                         temperature=pc.TEMPERATURE, seed=seed)
    rows = []
    for c, (report, history), trace in zip(cases, finals, traces):
        rows.append({"id": c["id"], "section": c["section"], "report": report,
                     "findings": issues(report), "said": pc.said(history),
                     "messages": sum(who == "Customer" for who, _ in history),
                     **pc.team.cost(trace), "trace": trace})
    print(f"  {form} (seed {seed}): faults {found(rows)}", flush=True)
    return rows


def found(rows):
    """The seeded faults that appear in some report."""
    return sorted(SECTIONS_WITH_FAULT & {s for r in rows for s in r["findings"]})


def summary(rows):
    """Faults found, sections reported without a fault, faults said and reported,
    and cost."""
    return {"faults": found(rows),
            "false_alarms": sum(s not in SECTIONS_WITH_FAULT
                                for r in rows for s in r["findings"]),
            "said": sorted({s for r in rows for s in r["said"]}),
            "reported": sum(r["section"] in r["said"] and
                            r["section"] in r["findings"] for r in rows),
            "said_on_topic": sum(r["section"] in r["said"] for r in rows),
            "messages": round(sum(r["messages"] for r in rows) / len(rows), 2),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows)}


def main(file=FILE):
    """The four forms with the three seeds, except what is already saved."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = json.loads((pc.ROOT / "data" / "queries" / "simulated_customers.json")
                       .read_text(encoding="utf-8"))
    for seed in (1, 2, 3):
        for form in pc.FORMS:
            key = f"{form} · seed {seed} · report without quotes"
            if key in results:   # already done in another run
                continue
            rows = run_all(model, form, cases, seed)
            results[key] = {"summary": summary(rows), "rows": rows}
            Path(file).write_text(json.dumps(results, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    for seed in (1, 2, 3):
        for form in pc.FORMS:
            key = f"{form} · seed {seed} · report without quotes"
            r = results[key]["summary"]
            print(f"{key:56s} faults {r['faults']}  false alarms "
                  f"{r['false_alarms']}  said {r['said']}  reported "
                  f"{r['reported']}/{r['said_on_topic']}  messages {r['messages']}"
                  f"  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
