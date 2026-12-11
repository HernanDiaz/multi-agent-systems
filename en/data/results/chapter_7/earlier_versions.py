"""Earlier versions of chapter 7, which the chapter cites but practice.py no
longer runs.

- "· no scopes": the first fixed turns and the first handoff tool. The
  specialists were not told what each department handles (practice.scope), and
  the sentences that asked them to pass were shorter, without "even if you think
  you know the answer". Fixed turns and the three forms of handoff.
- "moderator with a note · order only in the instructions": the first handoff
  note. The specialist who had the case was told to hand it over only in its
  instructions; its task was the conversation with the new message, as in the
  other forms, without the paragraph saying that it is not the one who answers.

Everything else is practice.py's: three seeds, temperature 0.7, the 20
conversations. The results go to chapter_07/results.json, next to the others;
keys already saved are skipped.
Usage, from the en/ folder: python data/results/chapter_7/earlier_versions.py"""
import importlib
import json
import sys
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results.json"
FIRST_PASS = (" If the question is not for your department, reply only with the "
              "word PASS, with no ANSWER line.")
FIRST_HANDOFF = (" If the customer's new message is for another department, don't "
                 "answer it: hand the case over with the transfer tool and finish.")


# --- No scopes ---------------------------------------------------------------

def rotation_without_scopes(case, trace):
    """practice.rotation with the first sentence and without the scopes."""
    history, notes = [], {"wasted": 0, "who": []}
    for turn in case["turns"]:
        for department in pc.ROTATION:
            agent = pc.specialist(department, FIRST_PASS)
            task = pc.with_history(history, turn["message"])
            text = yield from agent.work(task, trace)
            if (text or "").strip().upper().startswith("PASS"):
                notes["wasted"] += 1
                continue
            text = yield from pc.serve(agent, task, trace, notes, text)
            break
        notes["who"].append(department)
        history += [("Customer", turn["message"]),
                    (pc.shop.NAMES[department], text)]
    return text, notes


def handoffs_without_scopes(case, trace, what):
    """practice.handoffs with the first handoff sentence and without the scopes."""
    history, notes = [], {"wasted": 0, "who": []}
    first = case["turns"][0]
    department = first["department"]
    text = yield from pc.serve(pc.specialist(department),
                               pc.with_history([], first["message"]), trace, notes)
    notes["who"].append(department)
    history += [("Customer", first["message"]), (pc.shop.NAMES[department], text)]
    message = case["turns"][1]["message"]
    task = pc.with_history(history, message)
    expected = case["turns"][1]["department"]
    for _ in range(3):                      # at most, two handoffs in a row
        mailbox = {}
        agent = pc.specialist(department, FIRST_HANDOFF,
                              [pc.transfer_tool(mailbox, what, department)])
        text = yield from pc.serve(agent, task, trace, mailbox)
        notes["repeat_questions"] = (notes.get("repeat_questions", 0)
                                     + mailbox.get("repeat_questions", 0))
        if "transferred" not in mailbox:
            break
        notes["wasted"] += mailbox["transferred"] != expected   # wrong handoff
        department = mailbox["transferred"]
        if what == "message":
            task = f"Customer message: \"{message}\""
        elif what == "conversation":
            task = pc.with_history(history, message)
        else:
            task = (f"Handoff note from your colleague:\n{mailbox['note']}\n\n"
                    f"Customer message: \"{message}\"")
    notes["who"].append(department)
    return text, notes


# --- The first handoff note --------------------------------------------------

def first_write_note(department, target, task, trace):
    """practice.write_note with the order only in the instructions: the task is
    the conversation with the new message, as it is."""
    mailbox = {}
    agent = pc.specialist(
        department, f" The moderator has decided that the new message will be "
        f"handled by {pc.shop.NAMES[target]}. Don't answer it: hand the case over "
        f"to {target} with the transfer tool and finish.",
        [pc.transfer_tool(mailbox, "note", department)])
    yield from agent.work(task, trace)
    return mailbox.get("note", "(no note)")


def moderator_with_first_note(case, trace):
    """practice.moderator with a note, written with first_write_note."""
    history, notes = [], {"wasted": 0, "who": []}
    names = ", ".join(pc.ROTATION)
    for turn in case["turns"]:
        picks = pc.team.Agent(
            "moderator",
            f"You moderate the customer chat of North Cycles, a bike store. The "
            f"departments are: {names}. Read the conversation and the customer's new "
            f"message and reply only with the name of the department that should "
            f"answer it.", max_steps=1)
        task = pc.with_history(history, turn["message"])
        name = yield from picks.work(task, trace)
        said = pc.shop.normalize(name or "").replace("business sales", "business")
        department = next((d for d in pc.ROTATION if d in said.replace(" ", "_")),
                          "customer_service")
        previous = notes["who"][-1] if notes["who"] else department
        if department != previous:
            note = yield from first_write_note(previous, department, task, trace)
            task = (f"Handoff note from your colleague:\n{note}\n\n"
                    f"Customer message: \"{turn['message']}\"")
        notes["who"].append(department)
        text = yield from pc.serve(pc.specialist(department), task, trace, notes)
        history += [("Customer", turn["message"]),
                    (pc.shop.NAMES[department], text)]
    return text, notes


FORMS = {"fixed turns · no scopes": rotation_without_scopes,
         "handoff with the message · no scopes":
         lambda c, t: handoffs_without_scopes(c, t, "message"),
         "handoff with the conversation · no scopes":
         lambda c, t: handoffs_without_scopes(c, t, "conversation"),
         "handoff with a note · no scopes":
         lambda c, t: handoffs_without_scopes(c, t, "note"),
         "moderator with a note · order only in the instructions":
         moderator_with_first_note}


def main(file=FILE):
    """Runs the five forms with the three seeds, except what is already saved."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = pc.shop.queries("conversations.json")
    for seed in (1, 2, 3):
        for form in FORMS:
            key = f"{form} · seed {seed}"
            if key in results:   # already done in another run
                continue
            rows = pc.run_all(model, form, cases, seed, forms=FORMS)
            results[key] = {"summary": pc.summary(rows), "rows": rows}
            Path(file).write_text(json.dumps(results, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    for seed in (1, 2, 3):
        for form in FORMS:
            key = f"{form} · seed {seed}"
            r = results[key]["summary"]
            print(f"{key:66s} {r['correct']}/{r['cases']}  department "
                  f"{r['right_department']}  wasted {r['wasted']}  calls "
                  f"{r['calls']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
