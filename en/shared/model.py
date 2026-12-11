"""The model shared by every agent in the book.

It is loaded only once. Each agent is a separate conversation with the same model,
and the conversations waiting for an answer at the same time are generated
together, in a batch: the GPU takes almost as long to answer eight as one.
"""
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

GPU_MODEL = "Qwen/Qwen3-4B-Instruct-2507"  # with Colab's free T4 GPU
CPU_MODEL = "Qwen/Qwen3-1.7B"              # without a GPU: smaller and a worse agent


class Model:
    """A language model with its tokenizer and a counter of what it uses."""

    def __init__(self, name=None, max_batch=8, tokens_per_batch=24_000):
        gpu = torch.cuda.is_available()
        self.name = name or (GPU_MODEL if gpu else CPU_MODEL)
        self.tok = AutoTokenizer.from_pretrained(self.name)
        self.tok.padding_side = "left"   # in a batch, the texts are aligned right
        self.net = AutoModelForCausalLM.from_pretrained(
            self.name, dtype=torch.float16 if gpu else torch.float32)
        self.net.to("cuda" if gpu else "cpu").eval()
        self.max_batch = max_batch
        self.tokens_per_batch = tokens_per_batch  # GPU memory for one batch
        self.reset_usage()
        print(f"Model {self.name} on {'cuda' if gpu else 'cpu'}")

    def reset_usage(self):
        self.calls, self.input_tokens, self.output_tokens = 0, 0, 0
        self.seconds = 0.0

    def template(self, messages, tools=None):
        """The conversation as text, in the model's chat template."""
        return self.tok.apply_chat_template(messages, tools=tools or None,
                                            tokenize=False, add_generation_prompt=True)

    def count_tokens(self, text):
        return len(self.tok(text)["input_ids"])

    def generate(self, texts, max_tokens=600, temperature=0.0, seed=None):
        """A response for each text, as (text, input tokens, output tokens). The
        texts are sorted by length and generated in batches of at most max_batch
        texts and tokens_per_batch tokens. With temperature 0 the decoding is
        greedy."""
        lengths = [self.count_tokens(t) + max_tokens for t in texts]
        order = sorted(range(len(texts)), key=lambda i: lengths[i])
        responses = [None] * len(texts)
        batch = []
        for i in order + [None]:
            # A batch takes up on the GPU its longest text times the number of
            # texts: it is closed before it goes over tokens_per_batch.
            if batch and (i is None or len(batch) == self.max_batch
                          or lengths[i] * (len(batch) + 1) > self.tokens_per_batch):
                done = self._batch([texts[j] for j in batch], max_tokens,
                                   temperature, seed)
                for j, r in zip(batch, done):
                    responses[j] = r
                batch = []
            if i is not None:
                batch.append(i)
        return responses

    def _batch(self, texts, max_tokens, temperature, seed):
        start = time.time()
        inputs = self.tok(texts, return_tensors="pt", padding=True).to(self.net.device)
        options = dict(do_sample=False, temperature=None, top_p=None, top_k=None)
        if temperature > 0:
            if seed is not None:
                torch.manual_seed(seed)
            options = dict(do_sample=True, temperature=temperature, top_p=0.8, top_k=20)
        with torch.no_grad():
            output = self.net.generate(**inputs, max_new_tokens=max_tokens,
                                       pad_token_id=self.tok.eos_token_id, **options)
        length = inputs["input_ids"].shape[1]
        new = output[:, length:].cpu()
        responses = []
        for row, mask in zip(new, inputs["attention_mask"].cpu()):
            end = (row == self.tok.eos_token_id).nonzero()
            n = int(end[0]) + 1 if len(end) else len(row)
            text = self.tok.decode(row[:n], skip_special_tokens=True).strip()
            responses.append((text, int(mask.sum()), n))
            self.input_tokens += int(mask.sum())
            self.output_tokens += n
        self.calls += len(texts)
        del inputs, output
        if torch.cuda.is_available():
            torch.cuda.empty_cache()  # each batch has another length: without this
            #                           the reserved memory grows until the GPU is full
        self.seconds += time.time() - start
        return responses

    def usage(self):
        """What has been used since the last time the count was reset."""
        return {"calls": self.calls, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "seconds": round(self.seconds, 1)}
