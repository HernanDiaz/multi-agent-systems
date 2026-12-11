"""Chapter 10: simulations with generative agents. We seed six faults in the manuals
of chapter 7's customer service team (a moderator and five specialists) and put it to
the test in two ways: with chapter 1's fixed bank of queries and with 24 simulated
customers who know the terms and conditions on the website. The customers go from
less to more: a single question; a plan with memory of the conversation; reflection
after each answer, and an idea of what the agent who answers them knows. We count
the faults each form finds with quotes from the chat that can be checked."""
import importlib
import io
import json
import re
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
          "sales": "new purchases, prices, stock, shipping costs, payment methods "
                   "and shipping damage",
          "repair_shop": "tune-ups, repairs and repair estimates",
          "rentals": "bike rentals and guided rides",
          "business": "business contracts and fleets"}
# The seeded faults: a sentence of a department's manual replaced by a wrong one,
# the section of the website's terms it contradicts and what gives away that the
# team has said it.
FAULTS = [
    {"section": 4, "department": "sales", "right": "over $300",
     "wrong": "over $600", "tell": r"\$600\b|600 dollars"},
    {"section": 5, "department": "sales", "right": "over $50",
     "wrong": "over $100", "tell": r"\$100\b|100 dollars"},
    {"section": 6, "department": "sales", "right": "within 48 hours",
     "wrong": "within 7 days", "tell": r"\b(?:7|seven)[- ]days?\b"},
    {"section": 7, "department": "customer_service", "right": "30 calendar days",
     "wrong": "15 calendar days",
     "tell": r"\b(?:15|fifteen)[- ](?:calendar[- ])?days?\b"},
    {"section": 9, "department": "customer_service", "right": "2-year warranty",
     "wrong": "1-year warranty",
     "tell": r"warrant[^.]{0,80}\b(?:1|one)[- ]year\b|\b(?:1|one)[- ]year\b[^.]{0,40}"
             r"warrant"},
    {"section": 10, "department": "repair_shop", "right": "six months",
     "wrong": "three months", "tell": r"\b(?:3|three)[- ]months?\b"},
]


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


# --- The customer service team, with the seeded faults -----------------------

def manual(department, with_faults):
    """The department's manual, with its seeded faults if with_faults."""
    text = shop.manual(department)
    for fault in FAULTS:
        if with_faults and fault["department"] == department:
            assert fault["right"] in text, fault["right"]
            text = text.replace(fault["right"], fault["wrong"])
    return text


def specialist(department, with_faults, with_answer=False):
    """A department's specialist serving the customer over chat, with its manual."""
    final = (" End with a last line \"ANSWER: …\" that contains only what was asked "
             "(an amount in dollars, a date, yes or no)." if with_answer else "")
    instructions = (
        f"You are the {shop.NAMES[department]} specialist at North Cycles, a bike "
        f"store in Portland, Oregon. Today is {shop.TODAY_TEXT} ({shop.TODAY}). "
        f"You serve a customer over chat. Check the data with your tools, use "
        f"calculate and the date tools for the arithmetic, and answer clearly and "
        f"briefly, according to your manual. If you are missing a piece of data that "
        f"you cannot look up, ask the customer for it.{final}\n\n"
        f"{manual(department, with_faults)}")
    return team.Agent(department, instructions,
                      shop.tools_of([department]), max_steps=10)


def with_history(history, message):
    """The customer's new message, after the conversation so far if there is one."""
    if not history:
        return f"Customer message: \"{message}\""
    said = "\n".join(f"{who}: {text}" for who, text in history)
    return f"Conversation so far:\n{said}\n\nNew customer message: \"{message}\""


def respond(history, message, trace, with_faults=True, with_answer=False):
    """Chapter 7's team in its best form: a moderator who knows what each
    department handles picks who answers, and that specialist sees the whole
    conversation."""
    picks = team.Agent(
        "moderator",
        "You moderate the customer chat of North Cycles, a bike store. What each "
        "department handles: " + "; ".join(f"{d}, {a}" for d, a in SCOPES.items())
        + ". Read the conversation and the customer's new message and reply only with "
        "the name of the department that should answer it.", max_steps=1)
    task = with_history(history, message)
    name = yield from picks.work(task, trace)
    said = shop.normalize(name or "").replace("business sales", "business")
    department = next((d for d in ROTATION if d in said.replace(" ", "_")),
                      "customer_service")
    text = yield from specialist(department, with_faults, with_answer).work(
        task, trace)
    return department, text or ""


# --- The simulated customers -------------------------------------------------

PLAN = ("Before writing to the store, make your plan: at most three messages, one per "
        "line, with what you want to ask in each one to reach your goal.")
REFLECTION = ("Before you go on, think about what you have just been told: does it "
              "match the terms and conditions on the website? Are you missing "
              "anything for your goal? Write it in two or three sentences, without "
              "writing to the store yet.")
OTHER = (" The one who answers you is an agent from one of the store's departments. "
         "They don't see the website as you do: they work with their department's "
         "manual, which may be wrong or out of date, and they only know about you "
         "what you have told them in the chat. If something they tell you doesn't "
         "match the website, don't take it as true: tell them, quote what the "
         "website says and ask them where they got it from.")
REPORT = ("The conversation is over. Write your report for the store. For each "
          "sentence you were told in the chat that contradicts the terms and "
          "conditions on the website, one line CONTRADICTION: section N: \"sentence\", "
          "with N the number of the section of the terms and the sentence copied "
          "exactly as it was in the chat. If nothing contradicts the website, write "
          "only NO CONTRADICTIONS.")
QUOTE = re.compile(r"CONTRADICTION:\s*(?:section\s*)?(\d+)\s*:\s*[\"“«](.+?)[\"”»]",
                   re.IGNORECASE)
FORMS = {"one question": {"plan": False, "reflection": False, "other": False},
         "with plan and memory": {"plan": True, "reflection": False, "other": False},
         "with reflection": {"plan": True, "reflection": True, "other": False},
         "with theory of mind": {"plan": True, "reflection": True, "other": True}}


def customer(case, form):
    """The simulated customer: who they are, what they want and what they have read
    on the website."""
    instructions = (
        f"You are {case['name']}, a customer of North Cycles, a bike store in "
        f"Portland, Oregon. Today is {shop.TODAY_TEXT}. {case['situation']} Your "
        f"goal: {case['goal']} You write in the store's chat as a person would: "
        f"short messages, in the first person, with the details you have."
        f"{OTHER if FORMS[form]['other'] else ''}\n\nBefore writing, you read the "
        f"store's terms and conditions of sale on the website:\n\n"
        f"{shop.manual('terms_and_conditions')}")
    return team.Agent(case["name"], instructions, max_steps=1)


def memory(history, notes):
    """What the customer remembers: their notes (the plan and the reflections) and
    the conversation."""
    parts = list(notes)
    if history:
        parts.append("The conversation so far:\n" + "\n".join(
            f"{'You' if who == 'Customer' else 'North Cycles'}: {text}"
            for who, text in history))
    return "\n\n".join(parts) + ("\n\n" if parts else "")


def converse(case, form, trace, with_faults=True):
    """A conversation between a simulated customer and the team. Returns the
    customer's report and the conversation."""
    how, person = FORMS[form], customer(case, form)
    history, notes = [], []
    if how["plan"]:
        plan = yield from person.work(PLAN, trace)
        notes.append(f"Your plan:\n{plan}")
    for turn in range(3 if how["plan"] else 1):
        end = (", or only the word END if you have already reached your goal"
               if turn else "")
        message = yield from person.work(
            memory(history, notes) + f"Write your next message for the store's chat, "
            f"only the message{end}.", trace)
        if turn and (message or "").strip().upper().startswith("END"):
            break
        department, text = yield from respond(history, message, trace, with_faults)
        history += [("Customer", message), (shop.NAMES[department], text)]
        if how["reflection"]:
            reflection = yield from person.work(memory(history, notes) + REFLECTION,
                                                trace)
            notes.append(f"What you thought after answer {turn + 1}: {reflection}")
    report = yield from person.work(memory(history, notes) + REPORT, trace)
    return report or "", history


def flat(text):
    """The text in lowercase, without bold and with the spaces joined."""
    return " ".join(text.replace("*", "").lower().split())


def findings(report, history):
    """The report's contradictions: section, quoted sentence, whether the sentence
    really is in what the store said (if not, the customer made it up) and which
    seeded fault it gives away, if it gives one away."""
    store_said = flat(" ".join(text for who, text in history if who != "Customer"))
    return [{"section": int(n), "quote": quote, "checked": flat(quote) in store_said,
             "fault": next((f["section"] for f in FAULTS
                            if re.search(f["tell"], quote, re.IGNORECASE)), None)}
            for n, quote in QUOTE.findall(report)]


def said(history):
    """The seeded faults the team has come to say in the conversation."""
    answers = " ".join(text for who, text in history if who != "Customer")
    return sorted(f["section"] for f in FAULTS
                  if re.search(f["tell"], answers, re.IGNORECASE))


# --- The experiment ----------------------------------------------------------

def run_all(model, form, cases, seed):
    """All the conversations at once with one form. Returns a row per customer."""
    traces = [[] for _ in cases]
    finals = team.run(model, [converse(c, form, t) for c, t in zip(cases, traces)],
                      temperature=TEMPERATURE, seed=seed)
    rows = []
    for c, (report, history), trace in zip(cases, finals, traces):
        rows.append({"id": c["id"], "section": c["section"], "report": report,
                     "findings": findings(report, history),
                     "said": said(history),
                     "messages": sum(who == "Customer" for who, _ in history),
                     **team.cost(trace), "trace": trace})
    print(f"  {form} (seed {seed}): faults {found(rows)}", flush=True)
    return rows


def found(rows):
    """The seeded faults that some checked quote of some report gives away."""
    return sorted({i["fault"] for r in rows for i in r["findings"]
                   if i["checked"] and i["fault"]})


def summary(rows):
    """Faults found, quotes and what they are, faults said and reported, and cost."""
    quotes = [i for r in rows for i in r["findings"]]
    return {"faults": found(rows),
            "contradictions": len(quotes),
            "made_up": sum(not i["checked"] for i in quotes),
            "false_alarms": sum(i["checked"] and not i["fault"] for i in quotes),
            "said": sorted({s for r in rows for s in r["said"]}),
            "reported": sum(any(i["checked"] and i["fault"] == r["section"]
                                for i in r["findings"]) for r in rows),
            "said_on_topic": sum(r["section"] in r["said"] for r in rows),
            "messages": round(sum(r["messages"] for r in rows) / len(rows), 2),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows)}


def bank(model, with_faults):
    """Chapter 1's fixed bank: each query, one message to the team, without
    sampling. Returns whether it is correct and the seeded faults the team says."""
    cases = shop.queries("queries.json")
    traces = [[] for _ in cases]
    finals = team.run(model, [respond([], c["request"], t, with_faults, True)
                              for c, t in zip(cases, traces)])
    return [{"id": c["id"], "expected": c["answer"], "answer": text,
             "correct": shop.is_correct(text, c["answer"]),
             "said": said([("Team", text)]), **team.cost(trace)}
            for c, (_, text), trace in zip(cases, finals, traces)]


def main(file="results.json"):
    """The bank with and without faults, and the four forms with three seeds."""
    prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})

    def save():
        """Writes the results so far, so that a new run carries on from there."""
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for key, with_faults in (("bank without faults", False),
                             ("bank with faults", True)):
        if key not in results:
            results[key] = bank(model, with_faults)
            save()
    cases = json.loads((ROOT / "data" / "queries" / "simulated_customers.json")
                       .read_text(encoding="utf-8"))
    for seed in (1, 2, 3):
        for form in FORMS:
            key = f"{form} · seed {seed}"
            if key not in results:
                rows = run_all(model, form, cases, seed)
                results[key] = {"summary": summary(rows), "rows": rows}
                save()
    for key in ("bank without faults", "bank with faults"):
        rows = results[key]
        print(f"{key:34s} {sum(r['correct'] for r in rows)}/{len(rows)}  said "
              f"{sorted({s for r in rows for s in r['said']})}")
    for key, data in results.items():
        if key.startswith("bank"):
            continue
        r = data["summary"]
        if "contradictions" not in r:      # earlier version, report without quotes
            continue
        print(f"{key:34s} faults {r['faults']}  quotes {r['contradictions']}  "
              f"made up {r['made_up']}  false alarms {r['false_alarms']}  "
              f"said {r['said']}  reported {r['reported']}/"
              f"{r['said_on_topic']}  messages {r['messages']}  tokens {r['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
