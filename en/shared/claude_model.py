"""The model shared by every agent, served by the Claude API instead of the GPU.

It has the same interface as model.Model, so the agents and the scheduler do not
change: the conversations waiting at the same time are sent to the API together,
in parallel threads. The reader's own API key is read from ANTHROPIC_API_KEY.
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import anthropic

API_MODEL = "claude-haiku-5-5"


class Model:
    """A Claude model with a counter of what it uses."""

    def __init__(self, name=None, parallel=16):
        self.name = name or API_MODEL
        self.client = anthropic.Anthropic(max_retries=8)
        self.parallel = parallel
        self.reset_usage()
        print(f"Model {self.name} through the Claude API")

    def reset_usage(self):
        self.calls, self.input_tokens, self.output_tokens = 0, 0, 0
        self.seconds = 0.0

    def usage(self):
        """What has been used since the last time the count was reset, and what it
        costs at Claude Haiku 5.5's prices ($0.10 per million input tokens and
        $0.50 per million output tokens)."""
        dollars = (self.input_tokens * 0.10 + self.output_tokens * 0.50) / 1e6
        return {"calls": self.calls, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "seconds": round(self.seconds, 1), "dollars": round(dollars, 2)}

    def template(self, messages, tools=None):
        """The conversation as the text of an API request (JSON)."""
        return json.dumps({"messages": messages, "tools": tools or []},
                          ensure_ascii=False)

    def count_tokens(self, text):
        """An estimate: about 3.5 characters per token in English."""
        return int(len(text) / 3.5)

    def generate(self, texts, max_tokens=600, temperature=0.0, seed=None):
        """A response for each text, as (text, input tokens, output tokens). The
        API does not take a temperature or a seed: each call is a new sample."""
        start = time.time()
        with ThreadPoolExecutor(self.parallel) as pool:
            responses = list(pool.map(lambda t: self._one(t, max_tokens), texts))
        for _, n_in, n_out in responses:
            self.input_tokens += n_in
            self.output_tokens += n_out
        self.calls += len(texts)
        self.seconds += time.time() - start
        return responses

    def _one(self, text, max_tokens):
        request = json.loads(text)
        system, messages = to_api(request["messages"])
        tools = [{"name": s["function"]["name"],
                  "description": s["function"]["description"],
                  "input_schema": s["function"]["parameters"]}
                 for s in request["tools"]]
        options = {"tools": tools} if tools else {}
        answer = self.client.messages.create(
            model=self.name, max_tokens=max_tokens, system=system,
            messages=messages, thinking={"type": "disabled"}, **options)
        parts = []
        for block in answer.content:
            if block.type == "text":
                parts.append(block.text)
            elif block.type == "tool_use":
                call = {"name": block.name, "arguments": block.input}
                parts.append("<tool_call>\n" + json.dumps(call, ensure_ascii=False)
                             + "\n</tool_call>")
        return ("\n".join(parts).strip(), answer.usage.input_tokens,
                answer.usage.output_tokens)


def to_api(messages):
    """The book's messages (system, user, assistant with tool_calls, tool) in the
    shape of the Messages API: tool calls with an id and their results after them."""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    out, waiting = [], []          # waiting: ids of calls with no result yet
    def add(role, blocks):
        if out and out[-1]["role"] == role:
            out[-1]["content"] += blocks
        else:
            out.append({"role": role, "content": blocks})
    for i, m in enumerate(messages):
        if m["role"] == "system":
            continue
        if m["role"] == "assistant":
            blocks = [{"type": "text", "text": m["content"]}] if m["content"] else []
            waiting = []
            for k, c in enumerate(m.get("tool_calls", [])):
                waiting.append(f"call_{i}_{k}")
                blocks.append({"type": "tool_use", "id": waiting[-1],
                               "name": c["function"]["name"],
                               "input": c["function"]["arguments"]})
            add("assistant", blocks or [{"type": "text", "text": "..."}])
        elif m["role"] == "tool" and waiting:
            add("user", [{"type": "tool_result", "tool_use_id": waiting.pop(0),
                          "content": m["content"]}])
        else:                      # user, or a result whose call was trimmed away
            add("user", [{"type": "text", "text": m["content"] or "..."}])
    if out and out[0]["role"] == "assistant":
        out.insert(0, {"role": "user", "content": [{"type": "text", "text": "..."}]})
    return system, out
