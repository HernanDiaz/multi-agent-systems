"""Agents, messages and teams: the shared piece of every chapter.

An agent is a model with some instructions, some tools and its own conversation.
Here each agent works as a Python generator: when it needs the model to answer, it
stops with "yield" and hands over its conversation; the scheduler (run) gathers
the conversations that are waiting, generates them in a single batch and gives each
agent back its response. That way, an agent that delegates to another one only has
to wait for it with "yield from", and many agents work at the same time without
threads or processes.
"""
import inspect
import json
import re
from dataclasses import dataclass, field

INPUT_LIMIT = 12_000   # tokens of a conversation: more does not fit on the T4
MAX_TOKENS = 600       # new tokens per response


@dataclass
class Request:
    """What an agent hands to the scheduler when it needs the model."""
    agent: str
    messages: list
    schemas: list = field(default_factory=list)


@dataclass
class Response:
    """What the scheduler gives back: the text and what it cost."""
    text: str
    input_tokens: int
    output_tokens: int
    cut_off: bool = False   # the conversation no longer fit and nothing was generated


def tool(description, **parameters):
    """Decorates a function to use it as a tool. Each parameter is described with
    a sentence; they are all text unless it says "(number)"."""
    def decorate(function):
        properties = {name: {"type": "number" if "(number)" in text else "string",
                             "description": text.replace("(number)", "").strip()}
                      for name, text in parameters.items()}
        function.schema = {"type": "function", "function": {
            "name": function.__name__, "description": description,
            "parameters": {"type": "object", "properties": properties,
                           "required": list(parameters)}}}
        return function
    return decorate


def read_calls(text):
    """The calls {name, arguments} the model writes between <tool_call> and
    </tool_call>. A call that cannot be understood is left with name None."""
    calls = []
    for block in re.findall(r"<tool_call>(.*?)(?:</tool_call>|$)", text, re.S):
        try:
            data = json.loads(block.strip(), strict=False)
        except ValueError:
            data = None
        if isinstance(data, dict) and "name" in data:
            arguments = data.get("arguments", {})
            calls.append({"name": data["name"],
                          "arguments": arguments if isinstance(arguments, dict)
                          else {}})
        else:
            calls.append({"name": None, "arguments": {}})
    return calls


class Agent:
    """An agent: name, instructions and tools. The tools can be plain functions
    or generators that wait for other agents. "review", if given, looks at every
    final answer before accepting it: it returns None to accept it or a warning,
    which is given to the agent so that it keeps working. "memory", if given, is
    the maximum number of characters of its conversation (see trim)."""

    def __init__(self, name, instructions, tools=(), max_steps=10,
                 review=None, memory=None):
        self.name = name
        self.review = review
        self.instructions = instructions
        self.tools = {t.__name__: t for t in tools}
        self.schemas = [t.schema for t in tools]
        self.max_steps, self.memory = max_steps, memory

    def work(self, task, trace):
        """The agent's loop. Writes down every response and every tool in the
        trace, and returns its final answer (or "" if it runs out of steps or room)."""
        messages = [{"role": "system", "content": self.instructions},
                    {"role": "user", "content": task}]
        trace.append({"agent": self.name, "type": "task", "text": task})
        for _ in range(self.max_steps):
            if self.memory:
                trim(messages, self.memory)
            response = yield Request(self.name, messages, self.schemas)
            trace.append({"agent": self.name, "type": "response",
                          "text": response.text, "cut_off": response.cut_off,
                          "input_tokens": response.input_tokens,
                          "output_tokens": response.output_tokens})
            if response.cut_off:
                return ""
            calls = read_calls(response.text)
            if not calls:
                warning = self.review(response.text, trace) if self.review else None
                if warning is None:
                    return response.text
                messages += [{"role": "assistant", "content": response.text},
                             {"role": "user", "content": warning}]
                trace.append({"agent": self.name, "type": "warning", "text": warning})
                continue
            messages.append({"role": "assistant",
                             "content": response.text.split("<tool_call>")[0].strip(),
                             "tool_calls": [{"type": "function", "function": c}
                                            for c in calls if c["name"]]})
            for call in calls:
                result = yield from self.use(call)
                trace.append({"agent": self.name, "type": "tool",
                              "name": call["name"],
                              "arguments": call["arguments"],
                              "result": result})
                messages.append({"role": "tool", "name": call["name"] or "?",
                                 "content": json.dumps(result, ensure_ascii=False)})
        return ""

    def use(self, call):
        """Runs a tool. If it is a generator (another agent working), it waits for
        it to finish with yield from."""
        function = self.tools.get(call["name"])
        if function is None:
            return {"error": f"There is no tool {call['name']}."}
        try:
            if inspect.isgeneratorfunction(function):
                return (yield from function(**call["arguments"]))
            return function(**call["arguments"])
        except TypeError as error:
            return {"error": f"Invalid arguments: {error}"}


def in_parallel(jobs):
    """Waits for several jobs (generators) at once and returns their results in
    order. Every time it stops, it hands the scheduler the requests of all of them."""
    results = [None] * len(jobs)
    pending = {}
    for i, job in enumerate(jobs):
        _advance(i, job, None, pending, results)
    while pending:
        order = list(pending)
        responses = yield [pending[i][1] for i in order]
        for i, response in zip(order, responses):
            job = pending.pop(i)[0]
            _advance(i, job, response, pending, results)
    return results


def _advance(i, job, response, pending, results):
    """Takes a job to its next request, or stores its result."""
    try:
        request = job.send(response)
    except StopIteration as end:
        results[i] = end.value
    else:
        pending[i] = (job, request)


def run(model, jobs, max_tokens=MAX_TOKENS, temperature=0.0, seed=None):
    """The scheduler. Takes several jobs at once to the end: in every round it
    gathers all the pending requests (from any agent) and generates them in
    batches. Returns the result of each job, in order."""
    return _run_to_end(in_parallel(jobs), model, max_tokens, temperature,
                       seed)


def _run_to_end(job, model, max_tokens, temperature, seed):
    try:
        requests = job.send(None)
        while True:
            requests = job.send(_respond(model, requests, max_tokens,
                                         temperature, seed))
    except StopIteration as end:
        return end.value


def _respond(model, requests, max_tokens, temperature, seed):
    """A response for each request. A request can be a list of requests (an
    agent waiting for several at once): it is answered with a list."""
    flat = []
    def flatten(r):
        if isinstance(r, list):
            for q in r:
                flatten(q)
        else:
            flat.append(r)
    flatten(requests)
    texts = [model.template(r.messages, r.schemas) for r in flat]
    lengths = [model.count_tokens(t) for t in texts]
    fit = [i for i, n in enumerate(lengths) if n <= INPUT_LIMIT]
    generated = {i: Response(*r) for i, r in zip(
        fit, model.generate([texts[i] for i in fit], max_tokens, temperature,
                            seed))}
    responses = iter([generated[i] if i in generated
                      else Response("", lengths[i], 0, cut_off=True)
                      for i in range(len(flat))])
    def rebuild(r):
        return [rebuild(q) for q in r] if isinstance(r, list) else next(responses)
    return rebuild(requests)


def cost(trace, agent=None):
    """Model calls and tokens written down in a trace (of one agent or of all)."""
    rows = [t for t in trace if t["type"] == "response"
            and (agent is None or t["agent"] == agent)]
    return {"calls": len(rows),
            "input_tokens": sum(t["input_tokens"] for t in rows),
            "output_tokens": sum(t["output_tokens"] for t in rows)}


def show(trace, width=300):
    """Prints a trace in a readable way: who gets which task, what it answers and
    which tools it uses."""
    for t in trace:
        who = f"[{t['agent']}]"
        if t["type"] == "task":
            print(f"{who} TASK: {t['text'][:width]}")
        elif t["type"] == "response":
            print(f"{who} {t['text'][:width]}")
        elif t["type"] == "warning":
            print(f"{who} WARNING: {t['text'][:width]}")
        else:
            arguments = json.dumps(t["arguments"], ensure_ascii=False)[:width // 2]
            result = json.dumps(t["result"], ensure_ascii=False)[:width // 2]
            print(f"{who}   -> {t['name']}({arguments}) = {result}")


def trim(messages, max_chars, intact=2):
    """If the conversation goes over max_chars, replaces the oldest tool results
    with a short notice, except the last "intact" ones. That way an agent with
    many steps does not run out of room: what it read long ago can be asked for
    again."""
    old = [m for m in messages if m["role"] == "tool"
           and not m["content"].startswith('{"notice": "Old result')]
    old = old[:-intact] if intact else old
    while sum(len(m["content"]) for m in messages) > max_chars and old:
        message = old.pop(0)
        message["content"] = json.dumps(
            {"notice": "Old result trimmed; ask for it again if you need it.",
             "start": message["content"][:150]}, ensure_ascii=False)
