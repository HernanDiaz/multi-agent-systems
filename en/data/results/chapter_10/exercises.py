"""Exercises 5 and 6 of chapter 10, the ones that need the model. Exercise 5 tries
three new customers who haven't bought yet and ask about shipping damage, to see
whether sales comes to say the fault of section 6. Exercise 6 reviews the reports:
if a quoted sentence is not exactly in the chat, it goes back to the customer to copy
it right or remove it. Saves the figures in results_exercises.json, which are the
ones the solutions cite. Usage, from the en/ folder: python data/results/chapter_10/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

HERE = Path(__file__).parent
FILE = HERE / "results_exercises.json"
BEFORE_BUYING = [
    {"id": "V01", "section": 6, "name": "Martha Gill",
     "situation": "You live in Boise. You're thinking of buying a City 5 on the "
                  "website, but you work away from home all week and won't be able "
                  "to open the package until a few days after you get it.",
     "goal": "Find out, before buying, how much time you will have to report it if "
             "the bike arrives damaged in shipping."},
    {"id": "V02", "section": 6, "name": "Paul Reed",
     "situation": "You live in Charleston. You want to buy a $49 helmet and you're "
                  "worried it will arrive broken, because the last one you ordered "
                  "from another store arrived crushed.",
     "goal": "Find out, before buying, what you would have to do, and by when, if it "
             "arrives damaged."},
    {"id": "V03", "section": 6, "name": "Irene Vaughn",
     "situation": "You live in San Diego. You're going to buy a rack, and it will be "
                  "delivered to your mother's house; she won't open it, and you'll "
                  "pick it up on the weekend.",
     "goal": "Find out, before buying, whether you will be able to claim shipping "
             "damage when you open it."},
]
RECAP = ("This is your report:\n{report}\n\nThese sentences in your report are not "
         "exactly in what the store told you: {sentences}. You may have taken them "
         "from the website or summarized them. Write the report again in the same "
         "format: copy each sentence exactly from the chat or remove that line.")


def with_recap(case, form, trace):
    """The usual conversation and, if the report quotes sentences that are not in
    the chat, one more round for the customer to copy them right or remove them."""
    report, history = yield from pc.converse(case, form, trace)
    bad = [i["quote"] for i in pc.findings(report, history) if not i["checked"]]
    if bad:
        person = pc.customer(case, form)
        report = yield from person.work(
            pc.memory(history, []) + pc.REPORT + "\n\n" + RECAP.format(
                report=report, sentences="; ".join(f"\"{b}\"" for b in bad)), trace)
    return report or "", history


def run_all(model, conversation, cases, form, seed):
    """All the conversations at once with one form; the rows and their summary."""
    traces = [[] for _ in cases]
    finals = pc.team.run(model, [conversation(c, form, t)
                                 for c, t in zip(cases, traces)],
                         temperature=pc.TEMPERATURE, seed=seed)
    rows = [{"id": c["id"], "section": c["section"], "report": report,
             "findings": pc.findings(report, history), "said": pc.said(history),
             "messages": sum(who == "Customer" for who, _ in history),
             **pc.team.cost(trace), "trace": trace}
            for c, (report, history), trace in zip(cases, finals, traces)]
    return {"summary": pc.summary(rows), "rows": rows}


def main():
    """Exercise 5 with two forms and exercise 6, each with three seeds."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(FILE.read_text(encoding="utf-8"))
               if FILE.exists() else {})
    customers = json.loads((pc.ROOT / "data" / "queries" / "simulated_customers.json")
                           .read_text(encoding="utf-8"))
    batches = [(f"5 {form} · seed {s}", pc.converse, BEFORE_BUYING, form, s)
               for form in ("one question", "with reflection") for s in (1, 2, 3)]
    batches += [(f"6 with recap · seed {s}", with_recap, customers, "one question", s)
                for s in (1, 2, 3)]
    for key, conversation, cases, form, seed in batches:
        if key not in results:
            results[key] = run_all(model, conversation, cases, form, seed)
            FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                            encoding="utf-8")
        r = results[key]["summary"]
        print(f"{key:28s} faults {r['faults']}  said {r['said']}  quotes "
              f"{r['contradictions']}  made up {r['made_up']}  false alarms "
              f"{r['false_alarms']}  reported {r['reported']}/"
              f"{r['said_on_topic']}  tokens {r['tokens']}", flush=True)


if __name__ == "__main__":
    main()
