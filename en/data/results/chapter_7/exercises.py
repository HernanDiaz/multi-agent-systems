"""The chapter 7 exercises that need the model: fixed turns with customer service
last (exercise 4), handoffs with the order also in the task (exercise 5), a handoff
note without "checked data" (exercise 6) and a moderator that knows what each
department handles (exercise 7). Saves the figures in results_exercises.json, which
are the ones the solutions cite.
Usage, from the en/ folder: python data/results/chapter_7/exercises.py"""
import importlib
import json
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results_exercises.json"
SERVICE_LAST = ["sales", "repair_shop", "rentals", "business", "customer_service"]
SCOPES = " What each department handles: " + "; ".join(
    f"{department}, {what}" for department, what in pc.SCOPES.items()) + "."
REMEMBER = ("\n\nBefore you answer, think about whether this message is for your "
            "department." + pc.HANDOFF + SCOPES)


def short_note(mailbox, start):
    """The handoff tool with a note without "checked data": whoever writes it can
    only say who the customer is and what is still pending."""
    @pc.team.tool(
        "Hand the case over to another department with a handoff note. Whoever "
        "receives it does not see the conversation: only your note and the "
        "customer's last message.",
        department=f"One of: {', '.join(pc.ROTATION)}",
        customer="Who the customer is: name or company, and their order numbers",
        pending="What the customer is asking for and is still open")
    def transfer(department, customer, pending):
        """Leaves in the mailbox where the case goes and the short note."""
        key = department.replace(" ", "_")
        mailbox["transferred"] = key if key in pc.ROTATION else start
        mailbox["note"] = f"Customer: {customer}\nPending: {pending}"
        return {"transferred": True}
    return transfer


def moderator_short_note(case, trace):
    """The moderator with the conversation, except that when the department changes
    the new one receives only the short note and the last message."""
    history, notes = [], {"wasted": 0, "who": []}
    for turn in case["turns"]:
        picks = pc.team.Agent(
            "moderator",
            f"You moderate the customer chat of North Cycles, a bike store. The "
            f"departments are: {', '.join(pc.ROTATION)}. Read the conversation and "
            f"the customer's new message and reply only with the name of the "
            f"department that should answer it.", max_steps=1)
        task = pc.with_history(history, turn["message"])
        name = yield from picks.work(task, trace)
        said = pc.shop.normalize(name or "").replace("business sales", "business")
        department = next((d for d in pc.ROTATION if d in said.replace(" ", "_")),
                          "customer_service")
        previous = notes["who"][-1] if notes["who"] else department
        if department != previous:
            mailbox = {}
            agent = pc.specialist(previous, "", [short_note(mailbox, previous)])
            yield from agent.work(
                f"{task}\n\nYou are not the one who answers this new message: "
                f"{pc.shop.NAMES[department]} will handle it. Your only job now is to "
                f"hand the case over with the transfer tool, with a note that helps "
                f"them answer it.", trace)
            task = (f"Handoff note from your colleague:\n"
                    f"{mailbox.get('note', '(no note)')}\n\n"
                    f"Customer message: \"{turn['message']}\"")
        notes["who"].append(department)
        text = yield from pc.serve(pc.specialist(department), task, trace, notes)
        history += [("Customer", turn["message"]),
                    (pc.shop.NAMES[department], text)]
    return text, notes


RUNS = {
    "fixed turns · customer service last":
        (lambda c, t: pc.rotation(c, t, order=SERVICE_LAST), (1,)),
    "handoff with the conversation · order in the task":
        (lambda c, t: pc.handoffs(c, t, "conversation", remember=REMEMBER), (1,)),
    "moderator with a short note": (moderator_short_note, (1, 2, 3)),
    "moderator with scopes":
        (lambda c, t: pc.moderator(c, t, extra=SCOPES), (1, 2, 3)),
}


def main():
    """Runs each exercise with its seeds and saves the results as it goes."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    cases = pc.shop.queries("conversations.json")
    results = (json.loads(FILE.read_text(encoding="utf-8"))
               if FILE.exists() else {})
    for name, (form, seeds) in RUNS.items():
        for seed in seeds:
            key = f"{name} · seed {seed}"
            if key in results:
                continue
            rows = pc.run_all(model, name, cases, seed, {name: form})
            results[key] = {"summary": pc.summary(rows), "rows": rows}
            FILE.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    for key, data in results.items():
        r = data["summary"]
        print(f"{key:58s} {r['correct']}/{r['cases']}  department "
              f"{r['right_department']}  wasted {r['wasted']}  repeat questions "
              f"{r['repeat_questions']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main()
