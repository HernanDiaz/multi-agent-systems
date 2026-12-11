"""Chapter 7: group conversations and handoffs. A customer writes two messages in a
row, each one for a different department. We measure two things: who answers each
message (fixed turns, a moderator who picks, or one agent passing it to another)
and what the agent who receives the case takes along (only the message, the whole
conversation, a handoff note or what its colleague looked up with the tools). The
baseline is the customer who writes both messages together."""
import importlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path.cwd()                           # where data/ and shared/ are
REPOSITORY = ("https://github.com/HernanDiaz/multi-agent-systems/"
              "archive/refs/heads/main.zip")
team = shop = None                          # the shared modules, after prepare()
TEMPERATURE = 0.7
ROTATION = ["customer_service", "sales", "repair_shop", "rentals", "business"]
SCOPES = {"customer_service": "orders already placed, deliveries, returns, "
                              "warranties and customer details",
          "sales": "new purchases, prices, stock and shipping costs",
          "repair_shop": "tune-ups, repairs and repair estimates",
          "rentals": "bike rentals and guided rides",
          "business": "business contracts and fleets"}
ALREADY_SAID = ("I already gave you all my details earlier in this same conversation. "
                "I have nothing more to add.")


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


# --- The specialists ---------------------------------------------------------

def scope(department):
    """What each department handles, so the specialist knows what is not its own."""
    others = "; ".join(f"{d}: {SCOPES[d]}" for d in ROTATION if d != department)
    return (f" Your department only handles {SCOPES[department]}. The other "
            f"departments handle their own matters ({others}).")


def specialist(department, extra="", tools=(), review=None):
    """A department's specialist serving the customer over chat, with its manual."""
    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles, a bike "
        f"store in Portland, Oregon. Today is {shop.TODAY_TEXT} ({shop.TODAY}). "
        f"You serve a customer over chat. Check the data with your tools and use "
        f"calculate and the date tools for the arithmetic. If you are missing a piece "
        f"of data that you cannot look up, ask the customer for it and do not write "
        f"the ANSWER line. If you answer, end with a last line \"ANSWER: …\" that "
        f"contains only what was asked (an amount in dollars, a date, yes or no)."
        f"{extra}"
        f"\n\n{shop.manual(department)}")
    return team.Agent(department,
                      instructions, shop.tools_of([department]) +
                      list(tools), max_steps=10, review=review)


def conversation(history):
    """What has been said so far, as text: only the messages, not the tools each
    agent has used."""
    return "\n".join(f"{who}: {text}" for who, text in history)


def with_history(history, message):
    """The customer's new message, after the conversation so far if there is one."""
    if not history:
        return f"Customer message: \"{message}\""
    return (f"Conversation so far:\n{conversation(history)}\n\n"
            f"New customer message: \"{message}\"")


def serve(agent, task, trace, notes, text=None):
    """An agent answers (or has already answered, if text is given). If it asks
    something instead of answering (there is no ANSWER line), the customer tells it
    that they already said everything and the agent tries once more, with the
    question and the reply in view."""
    if text is None:
        text = yield from agent.work(task, trace)
    if "ANSWER:" not in (text or "").upper() and "transferred" not in notes:
        notes["repeat_questions"] = notes.get("repeat_questions", 0) + 1
        task += f"\n\nYou asked them: \"{text}\"\nThe customer: \"{ALREADY_SAID}\""
        text = yield from agent.work(task, trace)
    return text


# --- Who speaks next ---------------------------------------------------------

def rotation(case, trace, what="conversation", order=ROTATION):
    """Fixed turns: the departments, always in the same order, read the message and
    the first one whose turn it is answers; the others say PASS."""
    history, notes = [], {"wasted": 0, "who": []}
    for turn in case["turns"]:
        for department in order:
            agent = specialist(
                department, scope(department) + " If the new message is not for your "
                "department, reply only with the word PASS, with no ANSWER line, "
                "even if you think you know the answer.")
            task = with_history(history, turn["message"])
            text = yield from agent.work(task, trace)
            if (text or "").strip().upper().startswith("PASS"):
                notes["wasted"] += 1
                continue
            text = yield from serve(agent, task, trace, notes, text)
            break
        notes["who"].append(department)
        history += [("Customer", turn["message"]), (shop.NAMES[department], text)]
    return text, notes


def moderator(case, trace, what="conversation", extra=""):
    """A moderator reads the conversation and picks which department answers. If the
    department changes, "what" is what the new one takes along: the message, the
    conversation, a note from the one who had the case or the conversation with
    what it looked up."""
    history, notes = [], {"wasted": 0, "who": []}
    names = ", ".join(ROTATION)
    for turn in case["turns"]:
        picks = team.Agent(
            "moderator",
            f"You moderate the customer chat of North Cycles, a bike store. The "
            f"departments are: {names}. Read the conversation and the customer's new "
            f"message and reply only with the name of the department that should "
            f"answer it.{extra}", max_steps=1)
        task = with_history(history, turn["message"])
        name = yield from picks.work(task, trace)
        said = shop.normalize(name or "").replace("business sales", "business")
        department = next((d for d in ROTATION if d in said.replace(" ", "_")),
                          "customer_service")
        previous = notes["who"][-1] if notes["who"] else department
        if department != previous and what == "message":
            task = f"Customer message: \"{turn['message']}\""
        elif department != previous and what == "note":
            note = yield from write_note(previous, department, task, trace)
            task = (f"Handoff note from your colleague:\n{note}\n\n"
                    f"Customer message: \"{turn['message']}\"")
        elif department != previous and what == "data":
            task = (f"What your colleague looked up with their tools:\n"
                    f"{consulted(trace)}\n\n{task}")
        notes["who"].append(department)
        text = yield from serve(specialist(department), task, trace, notes)
        history += [("Customer", turn["message"]), (shop.NAMES[department], text)]
    return text, notes


def one_message(case, trace):
    """The baseline: the customer writes both messages together to the department
    that has to answer the final question. No turns and no handoffs: nothing gets
    lost."""
    department = case["turns"][1]["department"]
    notes = {"wasted": 0, "who": [department]}
    message = " ".join(turn["message"] for turn in case["turns"])
    text = yield from serve(specialist(department),
                            f"Customer message: \"{message}\"", trace, notes)
    return text, notes


def consulted(trace):
    """The results of the tools the specialists have used so far, just as they came
    out: data that was really checked, with nobody summarizing it."""
    return "\n".join(f"{t['name']}({json.dumps(t['arguments'], ensure_ascii=False)})"
                     f" → {json.dumps(t['result'], ensure_ascii=False)}"
                     for t in trace if t["type"] == "tool")


def write_note(department, target, task, trace):
    """The one who had the case does not answer the new message: it hands it over
    to target with the note. If it never uses the tool, the other gets no note."""
    mailbox = {}
    agent = specialist(
        department, f" The moderator has decided that the new message will be handled "
        f"by {shop.NAMES[target]}. Don't answer it: hand the case over to {target} "
        f"with the transfer tool and finish.",
        [transfer_tool(mailbox, "note", department)])
    yield from agent.work(
        f"{task}\n\nYou are not the one who answers this new message: "
        f"{shop.NAMES[target]} will handle it. Your only job now is to hand the case "
        f"over with the transfer tool, with a note that helps them answer it.", trace)
    return mailbox.get("note", "(no note)")


def handoffs(case, trace, what="conversation", remember=""):
    """Handoffs: the first message is answered by the department the customer
    writes to. The second one reaches that same agent, which can answer it or
    hand the case over with the transfer tool. "what" is what the one who receives
    it takes along: only the message, the whole conversation or the handoff note."""
    history, notes = [], {"wasted": 0, "who": []}
    first = case["turns"][0]
    department = first["department"]
    text = yield from serve(specialist(department),
                            with_history([], first["message"]), trace, notes)
    notes["who"].append(department)
    history += [("Customer", first["message"]), (shop.NAMES[department], text)]
    message = case["turns"][1]["message"]
    task = with_history(history, message) + remember
    expected = case["turns"][1]["department"]
    for _ in range(3):                      # at most, two handoffs in a row
        mailbox = {}
        agent = specialist(department, scope(department) + HANDOFF,
                           [transfer_tool(mailbox, what, department)])
        text = yield from serve(agent, task, trace, mailbox)
        notes["repeat_questions"] = (notes.get("repeat_questions", 0)
                                     + mailbox.get("repeat_questions", 0))
        if "transferred" not in mailbox:
            break
        notes["wasted"] += mailbox["transferred"] != expected   # wrong handoff
        department = mailbox["transferred"]
        if what == "message":
            task = f"Customer message: \"{message}\""
        elif what == "conversation":
            task = with_history(history, message)
        else:
            task = (f"Handoff note from your colleague:\n{mailbox['note']}\n\n"
                    f"Customer message: \"{message}\"")
    notes["who"].append(department)
    return text, notes


HANDOFF = (" If the customer's new message is for another department, don't answer "
           "it, even if you think you know the answer: hand the case over with the "
           "transfer tool and finish.")


def transfer_tool(mailbox, what, start):
    """The handoff tool. With the note, it asks for the fields of a handoff note:
    who the customer is, what has been checked and what is still to be done."""
    if what != "note":
        @team.tool("Hand the case over to another department.",
                   department=f"One of: {', '.join(ROTATION)}")
        def transfer(department):
            """Leaves in the mailbox where the case goes."""
            key = department.replace(" ", "_")
            mailbox["transferred"] = key if key in ROTATION else start
            return {"transferred": True}
        return transfer

    @team.tool(
        "Hand the case over to another department with a handoff note. Whoever "
        "receives it does not see the conversation: only your note and the "
        "customer's last message.",
        department=f"One of: {', '.join(ROTATION)}",
        customer="Who the customer is: name or company, and their order numbers",
        checked_data="Everything you have looked up that may help, with its values "
                     "(dates, products, sizes, city, amounts)",
        pending="What the customer is asking for and is still open")
    def transfer(department, customer, checked_data, pending):
        """Leaves in the mailbox where the case goes and the note."""
        key = department.replace(" ", "_")
        mailbox["transferred"] = key if key in ROTATION else start
        mailbox["note"] = (f"Customer: {customer}\nChecked data: {checked_data}"
                           f"\nPending: {pending}")
        return {"transferred": True}
    return transfer


FORMS = {"one message": one_message,
         "fixed turns": rotation,
         "moderator": moderator,
         "moderator with the message": lambda c, t: moderator(c, t, "message"),
         "moderator with a note": lambda c, t: moderator(c, t, "note"),
         "moderator with the data": lambda c, t: moderator(c, t, "data"),
         "handoff with the message": lambda c, t: handoffs(c, t, "message"),
         "handoff with the conversation": lambda c, t: handoffs(c, t, "conversation"),
         "handoff with a note": lambda c, t: handoffs(c, t, "note")}


# --- The experiment ----------------------------------------------------------

def run_all(model, form, cases, seed, forms=FORMS):
    """All the conversations at once with one form. Returns a row per conversation."""
    traces = [[] for _ in cases]
    finals = team.run(model, [forms[form](c, t) for c, t in zip(cases, traces)],
                      temperature=TEMPERATURE, seed=seed)
    rows = []
    for c, (text, notes), trace in zip(cases, finals, traces):
        rows.append({"id": c["id"], "expected": c["answer"], "answer": text,
                     "correct": shop.is_correct(text, c["answer"]),
                     "right_department":
                         notes["who"][-1] == c["turns"][1]["department"],
                     "wasted": notes["wasted"],
                     "repeat_questions": notes.get("repeat_questions", 0),
                     "who": notes["who"], **team.cost(trace), "trace": trace})
    print(f"  {form} (seed {seed}): {sum(r['correct'] for r in rows)}/{len(rows)}",
          flush=True)
    return rows


def summary(rows):
    """Correct answers, right departments, wasted turns, repeat questions and cost."""
    return {"cases": len(rows), "correct": sum(r["correct"] for r in rows),
            "right_department": sum(r["right_department"] for r in rows),
            "wasted": sum(r["wasted"] for r in rows),
            "repeat_questions": sum(r["repeat_questions"] for r in rows),
            "calls": round(sum(r["calls"] for r in rows) / len(rows), 2),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows)}


def main(file="results.json", *forms):
    """The nine forms with the 20 conversations, with three seeds."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = shop.queries("conversations.json")
    for seed in (1, 2, 3):
        for form in forms or FORMS:
            key = f"{form} · seed {seed}"
            if key in results:   # already done in another run
                continue
            rows = run_all(model, form, cases, seed)
            results[key] = {"summary": summary(rows), "rows": rows}
            Path(file).write_text(json.dumps(results, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    for key, data in results.items():
        r = data["summary"]
        print(f"{key:44s} {r['correct']}/{r['cases']}  department "
              f"{r['right_department']}  wasted {r['wasted']}  repeat questions "
              f"{r['repeat_questions']}  calls {r['calls']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
