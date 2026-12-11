"""Earlier versions of the chapter 2 protocol, which the chapter cites but
practice.py no longer runs.

- "protocol with tools": the first attempt. The specialist did not answer with
  fields in the text, but by calling one of two tools, inform or cannot, and its
  gate only checked that it had called one.
- "cards and protocol · cannot without who": fields in the text, as now, but a
  cannot message had no WHO field and the gate did not stop a specialist from
  saying cannot about its own department's data. It is the run "before the
  gate", without sampling and with seeds 1 and 2.

In both, the front desk's protocol said of cannot only "the reason and what it is
missing". Everything else is practice.py's. The results go to
chapter_02/results.json, next to the others; keys already saved are skipped.
Usage, from the en/ folder: python data/results/chapter_2/earlier_versions.py"""
import importlib
import json
import sys
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results.json"
RUNS = [("protocol with tools", None),
        ("cards and protocol · cannot without who", None),
        ("cards and protocol · cannot without who", 1),
        ("cards and protocol · cannot without who", 2)]

FIRST_FRONT_DESK_PROTOCOL = """

Message protocol. You ask with ask(department, need, data): in "need", the exact
piece of data you want and in what form (a total amount including tax, a date, yes
or no…); in "data", everything you already know that helps the department. Each
department answers you with a message of one of these types:
- "inform": brings the result, its breakdown, the customer data it looked up and
  the assumptions it made. Check the assumptions: if another department can
  verify one of them, ask that department.
- "cannot": says the reason and what it is missing. Get what is missing (usually
  from another department) and ask again.
- "not_understood": your request did not follow the protocol; correct it."""

TOOLS_PROTOCOL = """

Message protocol. You don't answer with text: you answer the front desk with a
single tool, and then you finish.
- inform(result, breakdown, customer_data, assumptions) if you can give it what
  it needs. "result" is only the piece of data asked for, with the arithmetic
  done; "breakdown", how you calculated it; "customer_data", whatever you looked
  up about the customer that may help; "assumptions", what you took for granted
  without checking it (write "none" if there is nothing).
- cannot(reason, missing) if you are missing a piece of data that you cannot
  look up yourself: say which."""

# The current protocol without its last line, the WHO field.
PROTOCOL_WITHOUT_WHO = pc.SPECIALIST_PROTOCOL.rsplit("\nWHO:", 1)[0]
FIELDS_WITHOUT_WHO = {"inform": pc.FIELDS["inform"], "cannot": ["reason", "missing"]}


# --- The first attempt: answering with tools ---------------------------------

def tools_specialist(department):
    """A specialist that answers with the inform or cannot tool. Returns the agent
    and the mailbox where its message is left."""
    mailbox = {}

    @pc.team.tool("Sends the front desk the result of what it asked you for.",
                  result="Only the piece of data asked for, with the arithmetic "
                         "done",
                  breakdown="How you calculated it",
                  customer_data="Customer data you have looked up that may help",
                  assumptions="What you took for granted without checking it, or "
                              "\"none\"")
    def inform(result, breakdown, customer_data, assumptions):
        """Leaves the inform message in the mailbox."""
        mailbox["message"] = {"type": "inform", "from": department,
                              "result": result, "breakdown": breakdown,
                              "customer_data": customer_data,
                              "assumptions": assumptions}
        return {"sent": True}

    @pc.team.tool("Tells the front desk that you can't give it what it asks for "
                  "and which piece of data you are missing.",
                  reason="Why you cannot", missing="The piece of data you are missing")
    def cannot(reason, missing):
        """Leaves the cannot message in the mailbox."""
        mailbox["message"] = {"type": "cannot", "from": department,
                              "reason": reason, "missing": missing}
        return {"sent": True}

    def review(answer, trace):
        """None once a message has been sent; otherwise, the reminder."""
        if "message" in mailbox:
            return None
        return ("You haven't answered the front desk. Use inform or cannot, as the "
                "protocol says.")

    instructions = pc.protocol_specialist(department).instructions.replace(
        pc.SPECIALIST_PROTOCOL, TOOLS_PROTOCOL)
    agent = pc.team.Agent(department, instructions,
                          pc.shop.tools_of([department]) + [inform, cannot],
                          max_steps=10, review=review)
    return agent, mailbox


def reply_with_tools(department, task, trace):
    """The message the specialist leaves with its tools, or None."""
    agent, mailbox = tools_specialist(department)
    yield from agent.work(task, trace)
    return mailbox.get("message")


# --- Before the gate: cannot without WHO -------------------------------------

def read_without_who(text):
    """pc.read_message with the fields of that version: cannot has no WHO."""
    fields = {}
    for line in (text or "").splitlines():
        name, colon, value = line.strip(" *-").partition(":")
        if colon:
            fields[pc.shop.normalize(name.strip(" *"))] = value.strip(" *")
    kind = fields.get("type", "").replace(" ", "_").lower()
    if kind not in FIELDS_WITHOUT_WHO:
        return None, ["TYPE (inform or cannot)"]
    missing = [f.upper() for f in FIELDS_WITHOUT_WHO[kind] if not fields.get(f)]
    if missing:
        return None, missing
    return {"type": kind, **{f: fields[f] for f in FIELDS_WITHOUT_WHO[kind]}}, []


def specialist_without_who(department):
    """The protocol specialist with the gate that only checks the format."""
    def review(answer, trace):
        """None if the message can go out; otherwise, what is missing."""
        _, missing = read_without_who(answer)
        if not missing:
            return None
        return (f"Your message doesn't follow the protocol: {', '.join(missing)} is "
                f"missing. Write it again in the protocol's format, one field per "
                f"line.")

    instructions = pc.protocol_specialist(department).instructions.replace(
        pc.SPECIALIST_PROTOCOL, PROTOCOL_WITHOUT_WHO)
    return pc.team.Agent(department, instructions,
                         pc.shop.tools_of([department]), max_steps=10,
                         review=review)


def reply_without_who(department, task, trace):
    """The message the specialist writes, read without WHO, or None."""
    text = yield from specialist_without_who(department).work(task, trace)
    return read_without_who(text)[0]


# --- The front desk of both versions -----------------------------------------

def first_front_desk(message, trace, reply):
    """pc.protocol_front_desk with the first front desk protocol. reply runs a
    new specialist and returns its message (or None if it did not answer)."""

    @pc.team.tool("Asks a department for something according to the protocol and "
                  "returns its reply message.",
                  department=f"One of: {', '.join(pc.DEPARTMENTS)}",
                  need="The exact piece of data you need and in what form",
                  data="What you already know that helps the department")
    def ask(department, need, data):
        """Checks the request, passes it to a new specialist and reads its reply."""
        key = pc.shop.normalize(department).strip().replace(" ", "_")
        if key not in pc.DEPARTMENTS:
            return {"type": "not_understood",
                    "reason": f"Unknown department: use {', '.join(pc.DEPARTMENTS)}."}
        if not str(need).strip():
            return {"type": "not_understood", "reason": "\"need\" is missing."}
        received = yield from reply(key, pc.task_for(key, message, need, data),
                                    trace)
        return {"from": key, **(received or {"type": "cannot",
                                             "reason": "The department did not "
                                                       "answer.",
                                             "missing": "unknown"})}

    instructions = pc.front_desk_instructions(True, True).replace(
        pc.FRONT_DESK_PROTOCOL, FIRST_FRONT_DESK_PROTOCOL)
    return pc.team.Agent("front_desk", instructions,
                         [ask] + pc.shop.COMMON, max_steps=12)


FORMS = {"protocol with tools":
         lambda m, t: first_front_desk(m, t, reply_with_tools),
         "cards and protocol · cannot without who":
         lambda m, t: first_front_desk(m, t, reply_without_who)}


def main(file=FILE):
    """Runs each earlier version not yet saved and prints its figures."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = pc.shop.queries()
    pc.FORMS.update(FORMS)
    for form, seed in RUNS:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        rows = (pc.run_all(model, form, cases) if seed is None else
                pc.run_all(model, form, cases, temperature=0.7, seed=seed))
        results[key] = {"summary": pc.summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for form, seed in RUNS:
        key = form if seed is None else f"{form} · seed {seed}"
        r = results[key]["summary"]["total"]
        print(f"{key:48s} {r['correct']}/{r['queries']}  needed {r['all_needed']}  "
              f"unneeded {r['unneeded']}  calls {r['calls']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
