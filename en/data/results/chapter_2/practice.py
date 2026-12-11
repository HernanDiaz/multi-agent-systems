"""Chapter 2: communication and protocols. Agent cards and typed messages."""
import importlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path.cwd()                           # where data/ and shared/ are
REPOSITORY = ("https://github.com/HernanDiaz/multi-agent-systems/"
              "archive/refs/heads/main.zip")
DEPARTMENTS = ["sales", "customer_service", "repair_shop", "rentals", "business"]
team = shop = None                          # the shared modules, after prepare()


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


def cards(with_examples=True):
    """The departments' cards: what each agent can do, what it needs to be told
    and what it does not do. Without examples, each skill is left with just its
    name and its description."""
    path = shop.DATA / "cards.json"
    text = json.loads(path.read_text(encoding="utf-8"))
    if not with_examples:
        for card in text.values():
            for skill in card["skills"]:
                del skill["examples"]
    return text


# --- The instructions --------------------------------------------------------

FORMAT = ("Always end your answer with a last line \"ANSWER: …\" containing only "
          "what was asked: an amount in dollars (just the number), a date as "
          "YYYY-MM-DD, \"yes\" or \"no\", or the word asked for.")
INTRO = ("North Cycles is a bike store in Portland, Oregon. Today is "
         "Thursday, October 8, 2026 (2026-10-08).")
WHAT_IT_DOES = {"sales": "catalog, prices, stock, shipping and payments",
                "customer_service": "customers (city, details), orders, returns, "
                                    "exchanges and warranty",
                "repair_shop": "tune-ups, repairs, repair prices, history and schedule",
                "rentals": "bike rentals, deposits, insurance and guided rides",
                "business": "fleet purchases, leasing and maintenance for businesses"}


def task_for(department, customer_message, need, data=""):
    """What a specialist receives: the customer's original message and what the
    front desk needs from its department (chapter 1)."""
    text = (f"Customer message, as it arrived: \"{customer_message}\"\n\n"
            f"What the front desk needs to know from your department: {need}")
    if data:
        text += f"\n\nData the front desk already knows: {data}"
    return text


# --- Before: free text -------------------------------------------------------

def free_specialist(department):
    """The specialist of chapter 1: it answers in free text."""
    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles. "
        f"{INTRO} You receive questions from the store's front desk and answer "
        f"them with your tools and your manual. Check the data with the tools and "
        f"use calculate and the date tools for the arithmetic. Answer with the "
        f"complete result of your part, with the arithmetic already done, and with "
        f"any customer detail you have looked up that may help the front desk."
        f"\n\n{shop.manual(department)}")
    return team.Agent(department, instructions,
                      shop.tools_of([department]), max_steps=10)


def free_front_desk(message, trace, with_cards=False, with_examples=True,
                    with_limits=False, fields=("needs", "does_not_do")):
    """The front desk of chapter 1, with the original message. With cards, it knows
    the departments by their cards instead of by a line of description. With
    limits, each department's line also carries the fields of its card that say
    what it needs and what it does not do (or the ones given in fields)."""
    specialists = {d: free_specialist(d) for d in DEPARTMENTS}

    @team.tool("Asks a department of the store a question and returns its "
               "answer.",
               department=f"One of: {', '.join(DEPARTMENTS)}",
               question="What you need to know from that department")
    def consult(department, question):
        """Passes the question, with the customer's message, to the specialist."""
        key = shop.normalize(department).strip().replace(" ", "_")
        if key not in specialists:
            return {"error": f"Unknown department: use {', '.join(DEPARTMENTS)}."}
        answer = yield from specialists[key].work(
            task_for(key, message, question), trace)
        return {"department": key, "answer": answer or "(no answer)"}

    instructions = front_desk_instructions(with_cards, with_examples=with_examples,
                                           with_limits=with_limits, fields=fields)
    return team.Agent("front_desk", instructions,
                      [consult] + shop.COMMON, max_steps=10)


def front_desk_instructions(with_cards, with_protocol=False, with_examples=True,
                            with_limits=False, fields=("needs", "does_not_do")):
    """The front desk's instructions, with one line per department (with or
    without its limits) or with their cards, and with or without the protocol's
    rules."""
    if with_cards:
        who = ("The departments' cards say what each one can do, what it needs you "
               "to tell it and what it does not do:\n\n"
               + json.dumps(cards(with_examples), ensure_ascii=False, indent=1))
    elif with_limits:
        names = {"needs": "Needs", "does_not_do": "Does not do"}
        who = "Departments:\n" + "\n".join(
            f"- {d}: {WHAT_IT_DOES[d]}. "
            + " ".join(f"{names[c]}: {t[c]}" for c in fields)
            for d, t in cards().items())
    else:
        who = "Departments: " + "; ".join(f"{d}: {WHAT_IT_DOES[d]}"
                                          for d in DEPARTMENTS) + "."
    tool = "ask" if with_protocol else "consult"
    text = (f"You are the front desk at North Cycles. {INTRO} You have no data of "
            f"your own: to answer a customer, you ask the departments with {tool} "
            f"(one or several) and combine their answers. Use calculate and the "
            f"date tools for the arithmetic. {FORMAT}\n\n{who}")
    if with_protocol:
        text += FRONT_DESK_PROTOCOL
    return text


# --- After: typed messages ---------------------------------------------------

FRONT_DESK_PROTOCOL = """

Message protocol. You ask with ask(department, need, data): in "need", the exact
piece of data you want and in what form (a total amount including tax, a date, yes
or no…); in "data", everything you already know that helps the department. Each
department answers you with a message of one of these types:
- "inform": brings the result, its breakdown, the customer data it looked up and
  the assumptions it made. Check the assumptions: if another department can
  verify one of them, ask that department.
- "cannot": says the reason, what it is missing and who has it. Ask that
  department for it (or, if the customer has it, look for it in their message)
  and ask again.
- "not_understood": your request did not follow the protocol; correct it."""

SPECIALIST_PROTOCOL = """

Message protocol. Your final answer to the front desk is a message of one of these
two types, with one field per line and nothing else.
If you can give it what it needs:
TYPE: inform
RESULT: only the piece of data asked for, with the arithmetic done
BREAKDOWN: how you calculated it
CUSTOMER DATA: whatever you looked up about the customer that may help
ASSUMPTIONS: what you took for granted without checking it, or "none"
If you are missing a piece of data that you cannot look up yourself:
TYPE: cannot
REASON: why you cannot
MISSING: the piece of data you are missing
WHO: the department that has that data, or "customer\""""

FIELDS = {"inform": ["result", "breakdown", "customer data", "assumptions"],
          "cannot": ["reason", "missing", "who"]}


def read_message(text):
    """The fields of a protocol message ("FIELD: value", one per line), or the
    list of what it lacks to be one."""
    fields = {}
    for line in (text or "").splitlines():
        name, colon, value = line.strip(" *-").partition(":")
        if colon:
            fields[shop.normalize(name.strip(" *"))] = value.strip(" *")
    kind = fields.get("type", "").replace(" ", "_").lower()
    if kind not in FIELDS:
        return None, ["TYPE (inform or cannot)"]
    missing = [f.upper() for f in FIELDS[kind] if not fields.get(f)]
    if missing:
        return None, missing
    return {"type": kind, **{f: fields[f] for f in FIELDS[kind]}}, []


def protocol_specialist(department):
    """A specialist that answers with a typed message. The review gate checks the
    format and, if it fails, tells it exactly which field is missing. Nor does it
    let it say cannot for a piece of data its own department has."""
    def review(answer, trace):
        """None if the message can go out; otherwise, what to fix."""
        message, missing = read_message(answer)
        if missing:
            return (f"Your message doesn't follow the protocol: {', '.join(missing)} "
                    f"is missing. Write it again in the protocol's format, one field "
                    f"per line.")
        if message["type"] == "cannot" and department in shop.normalize(
                message["who"]).replace("business sales", "business").replace(" ", "_"):
            return ("You say your own department has that data: look it up with your "
                    "tools and answer. You can only say cannot if another department "
                    "or the customer has the data.")
        return None

    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles. "
        f"{INTRO} You receive requests from the store's front desk and answer "
        f"them with your tools and your manual. Check the data with the tools and "
        f"use calculate and the date tools for the arithmetic."
        f"{SPECIALIST_PROTOCOL}\n\n{shop.manual(department)}")
    return team.Agent(department, instructions,
                      shop.tools_of([department]), max_steps=10,
                      review=review)


def protocol_front_desk(message, trace, with_examples=True):
    """The front desk with cards and typed messages. Each request creates a new
    specialist, with its own mailbox, and returns the message it left."""

    @team.tool("Asks a department for something according to the protocol and "
               "returns its reply message.",
               department=f"One of: {', '.join(DEPARTMENTS)}",
               need="The exact piece of data you need and in what form",
               data="What you already know that helps the department")
    def ask(department, need, data):
        """Checks the request, passes it to a new specialist and reads its reply."""
        key = shop.normalize(department).strip().replace(" ", "_")
        if key not in DEPARTMENTS:
            return {"type": "not_understood",
                    "reason": f"Unknown department: use {', '.join(DEPARTMENTS)}."}
        if not str(need).strip():
            return {"type": "not_understood", "reason": "\"need\" is missing."}
        text = yield from protocol_specialist(key).work(
            task_for(key, message, need, data), trace)
        received, _ = read_message(text)
        return {"from": key, **(received or {"type": "cannot",
                                             "reason": "The department did not answer.",
                                             "missing": "unknown",
                                             "who": "unknown"})}

    return team.Agent("front_desk", front_desk_instructions(True, True, with_examples),
                      [ask] + shop.COMMON, max_steps=12)


# --- The experiment ----------------------------------------------------------

FORMS = {"free text": lambda m, t: free_front_desk(m, t),
         "with cards": lambda m, t: free_front_desk(m, t, with_cards=True),
         "cards without examples": lambda m, t: free_front_desk(m, t, with_cards=True,
                                                                with_examples=False),
         "text with limits": lambda m, t: free_front_desk(m, t, with_limits=True),
         "cards and protocol": protocol_front_desk}


def routing(trace, needed):
    """Which departments the front desk asked, whether all the needed ones are
    there and how many requests went to departments that were not needed."""
    asked = [shop.normalize(t["arguments"].get("department", "")).strip()
             .replace(" ", "_")
             for t in trace if t["type"] == "tool"
             and t["agent"] == "front_desk" and t["name"] in ("consult", "ask")]
    return {"asked": asked,
            "all_needed": set(needed) <= set(asked),
            "unneeded": sum(d not in needed for d in asked)}


def run_all(model, form, cases, temperature=0.0, seed=None):
    """All the queries at once with one form of communicating. Returns a row per
    query: correct or not, routing, calls, tokens and trace."""
    traces = [[] for _ in cases]
    jobs = [FORMS[form](c["request"], trace).work(c["request"], trace)
            for c, trace in zip(cases, traces)]
    start = time.time()
    finals = team.run(model, jobs, temperature=temperature, seed=seed)
    rows = [{"id": c["id"], "departments": c["departments"], "expected": c["answer"],
             "answer": final, "correct": shop.is_correct(final, c["answer"]),
             **routing(trace, c["departments"]), **team.cost(trace), "trace": trace}
            for c, final, trace in zip(cases, finals, traces)]
    print(f"  {form}: {sum(r['correct'] for r in rows)}/{len(rows)} correct, "
          f"{time.time() - start:.0f} s", flush=True)
    return rows


def summary(rows):
    """Correct answers, routing and cost, in total and in the queries that span
    several departments."""
    def part(s):
        """The counts of a group of rows."""
        return {"queries": len(s), "correct": sum(r["correct"] for r in s),
                "all_needed": sum(r["all_needed"] for r in s),
                "unneeded": sum(r["unneeded"] for r in s),
                "calls": sum(r["calls"] for r in s),
                "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in s)}
    return {"total": part(rows),
            "several": part([r for r in rows if len(r["departments"]) > 1])}


def main(file="results.json", seed=None):
    """The five forms of communicating with the 61 queries of the full store. With
    a seed, it repeats them with sampling (temperature 0.7)."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    cases = shop.queries()
    for form in FORMS:
        key = form if seed is None else f"{form} · seed {seed}"
        if key in results:   # already done in another run
            continue
        rows = (run_all(model, form, cases) if seed is None else
                run_all(model, form, cases, temperature=0.7, seed=int(seed)))
        results[key] = {"summary": summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for form, data in results.items():
        r = data["summary"]
        print(f"{form:22s} {r['total']['correct']}/{r['total']['queries']}  "
              f"several {r['several']['correct']}/{r['several']['queries']}  "
              f"needed {r['total']['all_needed']}  "
              f"unneeded {r['total']['unneeded']}  tokens {r['total']['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
