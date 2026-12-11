"""The first attempt of the chapter 3 supervisor, which the chapter and solution 5
cite but practice.py no longer runs. Its assign tool gave each subordinate the
customer's whole message with its task below it (practice.with_message, as
chapter 1's front desk does) instead of the bounded task (only_its_part); it
accepted the same subordinate twice in one call, and it returned each answer
whole, without picking out its ANSWER line. Everything else is practice.py's: the
same instructions for the supervisor, the area managers and the specialists.

The three forms that assign (the supervisor without review, the supervisor and
the hierarchy) on the 20 errands and the 23 multi-department queries, without
sampling. The results go to chapter_03/results.json, next to the others, under
the keys "… · first attempt"; keys already saved are skipped.
Usage, from the en/ folder: python data/results/chapter_3/earlier_versions.py"""
import importlib
import json
import sys
from pathlib import Path

import practice as pc

FILE = Path(__file__).parent / "results.json"


def first_dispatcher(subordinates, message, trace):
    """The first assign tool: the whole message in every task, one job per line
    (even for a repeated subordinate) and the answers whole."""
    listing = "; ".join(f"{n}: {d}" for n, (d, _) in subordinates.items())

    @pc.team.tool(f"Assigns several tasks at once and returns the answer of each "
                  f"one. Subordinates: {listing}.",
                  tasks='One task per line, in the form "name: task". Each task '
                        "says exactly which piece of data is needed.")
    def assign(tasks):
        """Launches the tasks at once and returns each subordinate's answer."""
        requested = []
        for line in tasks.splitlines():
            if ":" not in line:
                continue
            name, task = line.split(":", 1)
            key = pc.shop.normalize(name).strip(" -*·")
            if key not in subordinates:
                return {"error": f'"{name.strip()}" is not a subordinate: use '
                                 f"{', '.join(subordinates)}."}
            requested.append((key, task.strip()))
        if not requested:
            return {"error": 'Write one task per line: "name: task".'}
        jobs = [subordinates[key][1](pc.with_message(message, task), trace)
                for key, task in requested]
        answers = yield from pc.team.in_parallel(jobs)
        return [{"subordinate": key, "task": task,
                 "answer": answer or "(no answer)"}
                for (key, task), answer in zip(requested, answers)]
    return assign


def specialists(departments):
    """The subordinates of a supervisor or a manager: one specialist each."""
    return {d: (pc.WHAT_IT_DOES[d], lambda task, trace, d=d:
                pc.specialist(d).work(task, trace))
            for d in departments}


def with_first_dispatcher(agent, subordinates, message, trace):
    """The same agent as in practice.py (name, instructions and steps), with the
    first assign tool."""
    return pc.team.Agent(agent.name, agent.instructions,
                         [first_dispatcher(subordinates, message, trace)]
                         + pc.shop.COMMON, max_steps=agent.max_steps)


def supervisor(message, trace, reviews=True):
    """practice.supervisor with the first assign."""
    return with_first_dispatcher(pc.supervisor(message, trace, reviews),
                                 specialists(pc.DEPARTMENTS), message, trace)


def area_manager(area, message, trace):
    """practice.area_manager with the first assign."""
    return with_first_dispatcher(pc.area_manager(area, message, trace),
                                 specialists(pc.AREAS[area]), message, trace)


def hierarchy(message, trace):
    """practice.hierarchy with the first assign at both levels."""
    subordinates = {
        area: (f"head of the {area.replace('_', '-')} area: "
               f"{'; '.join(pc.WHAT_IT_DOES[d] for d in deps)}",
               lambda task, trace, area=area:
               area_manager(area, message, trace).work(task, trace))
        for area, deps in pc.AREAS.items()}
    return with_first_dispatcher(pc.hierarchy(message, trace), subordinates,
                                 message, trace)


FORMS = {"supervisor without review · first attempt":
         lambda m, t: supervisor(m, t, reviews=False).work(m, t),
         "supervisor · first attempt": lambda m, t: supervisor(m, t).work(m, t),
         "hierarchy · first attempt": lambda m, t: hierarchy(m, t).work(m, t)}


def main(file=FILE):
    """Runs each form not yet saved and prints the figures of the three."""
    pc.prepare()
    model = importlib.import_module("model").Model()
    results = (json.loads(Path(file).read_text(encoding="utf-8"))
               if Path(file).exists() else {})
    selection = pc.cases()
    pc.FORMS.update(FORMS)
    for form in FORMS:
        if form in results:   # already done in another run
            continue
        rows = pc.run_all(model, form, selection)
        results[form] = {"summary": pc.summary(rows), "rows": rows}
        Path(file).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    for form in FORMS:
        s = results[form]["summary"]
        print(f"{form:42s} errands {s['errands']['correct']}/"
              f"{s['errands']['cases']}  queries {s['queries']['correct']}/"
              f"{s['queries']['cases']}  calls {s['total']['calls']}  rounds "
              f"{s['total']['rounds']}  tokens {s['total']['tokens']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
