<div align="center">
  <h1>Multi-Agent Systems</h1>
  <h3><em>Designing and evaluating agent teams with open language models in Python</em></h3>
  <p>by <strong>Hernán Díaz Rodríguez, PhD</strong> · Professor at the University of Oviedo</p>
  <p>
    <a href="https://creativecommons.org/licenses/by-nc/4.0/"><img src="https://img.shields.io/badge/License-CC%20BY--NC%204.0-lightgrey.svg" alt="License: CC BY-NC 4.0"></a>
    <img src="https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white" alt="Python">
    <img src="https://img.shields.io/badge/Colab-free%20T4%20GPU-orange?logo=googlecolab" alt="Colab">
  </p>
  <p>
    <a href="https://www.amazon.com/dp/B0HVR6QFXN"><img src="https://img.shields.io/badge/Amazon-Paperback-FF9900?logo=amazon&logoColor=white" alt="Paperback on Amazon"></a>
    <a href="https://www.amazon.com/dp/B0HVQZ46SJ"><img src="https://img.shields.io/badge/Amazon-Kindle-FF9900?logo=amazon&logoColor=white" alt="Kindle on Amazon"></a>
  </p>
</div>

---

## The book

**Multi-Agent Systems** answers with experiments a question that is hardly ever measured: when is it worth splitting a job among several agents instead of giving it to one? The setting is **North Cycles**, a bicycle store in Portland, Oregon, with customer service, a repair shop, rentals, a warehouse, purchasing and programming, each department with its own manuals, data and tools. Each chapter builds a coordination pattern and compares it with the fair baseline, a single agent with the same model: typed messages and agent cards, supervisors and hierarchies, roles, voting and debate, swarms in parallel, group conversations and handoffs, shared memory, negotiation and auctions, simulated customers, a dissection of coordination failures and, in the final project, a software team with a planner, a programmer, a tester and a reviewer.

When the team doesn't win, the book says so and looks for the reason. It counts correct answers, but also tokens, calls, time and the failures that only appear when agents talk to each other. Everything is programmed in Python with **free, open models**: Qwen3-4B-Instruct-2507 on Colab's free GPU, shared by all the agents of a team. Each notebook can also run on Claude Haiku with your own API key, to compare. The key comparisons are repeated with three seeds, and every figure in the book comes from an experiment you can repeat in the chapter's notebook.

It belongs to the **AI in Practice** series: hands-on books on artificial intelligence, with original experiments, a notebook and a video in every chapter.

> *¿Prefieres español?* La edición española, **Sistemas multiagente**, está en la [raíz del repositorio](../).

---

## Chapters

Each chapter has its notebook on Google Colab and its video, with Robotín and the author. All the videos are in the [YouTube playlist](https://www.youtube.com/playlist?list=PLJQVS3EvmNjE).

| Ch. | Title | Notebook | Video |
|-----|-------|----------|-------|
| 1 | Why several agents | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/1_Why_several_agents.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=IwMI1nOkEbg&list=PLJQVS3EvmNjE) |
| 2 | Communication and protocols | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/2_Communication_and_protocols.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=mEksrpCK9Wc&list=PLJQVS3EvmNjE) |
| 3 | Supervisors and hierarchies | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/3_Supervisors_and_hierarchies.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=Gjs5i_9DLl8&list=PLJQVS3EvmNjE) |
| 4 | Roles and specialization | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/4_Roles_and_specialization.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=yLNlWjilbZ4&list=PLJQVS3EvmNjE) |
| 5 | Debate and voting | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/5_Debate_and_voting.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=X5-OQ1JYBUc&list=PLJQVS3EvmNjE) |
| 6 | Swarms in parallel | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/6_Swarms_in_parallel.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=YKCbQ0CKfQ4&list=PLJQVS3EvmNjE) |
| 7 | Group conversations and handoffs | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/7_Conversations_and_handoffs.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=ygnjaUIZxow&list=PLJQVS3EvmNjE) |
| 8 | Shared memory | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/8_Shared_memory.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=hn5aBg4YQFU&list=PLJQVS3EvmNjE) |
| 9 | Consensus and negotiation | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/9_Consensus_and_negotiation.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=6lZJkCzGNsE&list=PLJQVS3EvmNjE) |
| 10 | Simulations with generative agents | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/10_Simulations_with_agents.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=pS_HMXXrhwU&list=PLJQVS3EvmNjE) |
| 11 | Coordination failures and evaluation | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/11_Failures_and_evaluation.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=wDtnjSvq1Cg&list=PLJQVS3EvmNjE) |
| 12 | Project: a multi-agent software team | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/HernanDiaz/multi-agent-systems/blob/main/en/notebooks/12_Software_team.ipynb) | [![Watch on YouTube](https://img.shields.io/badge/YouTube-Watch-red?logo=youtube)](https://www.youtube.com/watch?v=R84UrFtmU3U&list=PLJQVS3EvmNjE) |

---

## How to use the notebooks

- Click **Open in Colab** and run the cells in order. The first cell installs the library versions the book was checked with.
- Turn on the free GPU: *Runtime → Change runtime type → T4 GPU*. The model takes about 8 GB and the first time it takes a few minutes to download. The parts that don't call the model, such as the ants in chapter 6, need no GPU.
- To use Claude Haiku instead, follow the steps in the notebook: save your API key as a Colab secret named `ANTHROPIC_API_KEY` and set `USE_CLAUDE = True`. It is optional and paid by you; the book's figures are Qwen's.
- The notebooks download the `en/data/` and `en/shared/` folders of this repository by themselves the first time.
- A full experiment takes hours; the notebooks run short samples, and the full results the book cites are saved in `data/results/chapter_N/`, so the exercises marked "no GPU" can be done with them. The figures may change slightly with another GPU or other library versions.

---

## Folder structure

```
en/
├── notebooks/         ← One notebook per chapter
├── shared/            ← The shared modules: agents and scheduler, the store's tools, the model
├── data/
│   ├── shop/              ← Catalog, customers, orders, repair shop, rentals, stock and manuals
│   ├── queries/           ← The case banks: queries, errands, estimates, conversations, simulated customers
│   ├── reviews/           ← The 200 reviews of chapter 6
│   ├── campaigns/         ← The flyers of chapter 8
│   ├── purchasing/        ← The purchases from suppliers of chapter 9
│   ├── north_cycles/      ← The store's program the software team works on
│   ├── tasks/             ← The tasks of chapter 12, with their hidden tests
│   ├── traces/            ← Saved traces analyzed in chapter 11
│   └── results/           ← The results of the book's experiments
├── notebook/N/        ← The book's links to each notebook on Colab
└── video/N/           ← The book's links to each video
```

---

## Data

North Cycles, its customers and all its data are fictional. Every case bank has a checkable answer, computed by a program from the manuals and the records, so correct answers are counted without anyone judging by hand.

| Folder | Contents |
|--------|----------|
| `shop/` | The departments' data and their manuals: sales, customer service, repair shop, rentals, business sales and general terms |
| `queries/` | 61 customer queries with their exact answer, the errands for the supervisor, the repair estimates, the two-message conversations and the simulated customers |
| `reviews/` | 200 labeled reviews (chapter 6) |
| `campaigns/` | The flyers with the offers to prepare (chapter 8) |
| `purchasing/` | The purchases from suppliers, with their maximum price |
| `north_cycles/` and `tasks/` | The store's management program, with its tests, and the tasks with hidden tests (chapter 12) |
| `traces/` | Saved traces analyzed in chapter 11: chapter 1's team, with the labels of its failures, and chapter 5's debates |
| `results/` | The book's runs with their traces, chapter by chapter |

---

<!-- serie:inicio -->
## The series

This book belongs to the **LLM Applications** track of the **AI in Practice** series. Each book can be read on its own, but this is the recommended order, from the first program with a language model to teams of agents.

| No. | Book | Code | Amazon |
|---|---|---|---|
| 5 | Building Applications with Language Models | [llm-engineering](https://github.com/HernanDiaz/llm-engineering/tree/main/en) | [Paperback](https://www.amazon.com/dp/B0HMX9N1KQ) · [Kindle](https://www.amazon.com/dp/B0HMX44VJ4) |
| 6 | Tools, MCP and Skills | [ai-tools-mcp-skills](https://github.com/HernanDiaz/ai-tools-mcp-skills/tree/main/en) | [Paperback](https://www.amazon.com/dp/B0HPDSVBL3) · [Kindle](https://www.amazon.com/dp/B0GX32NW6F) |
| 7 | Agents I: Foundations | [ai-agents-foundations](https://github.com/HernanDiaz/ai-agents-foundations/tree/main/en) | [Paperback](https://www.amazon.com/dp/B0HNHQY37X) · [Kindle](https://www.amazon.com/dp/B0HNHGF8PV) |
| 8 | Agents II: Working with Agents on Real Projects | [ai-agents-real-projects](https://github.com/HernanDiaz/ai-agents-real-projects/tree/main/en) | [Paperback](https://www.amazon.com/dp/B0HR182MD5) · [Kindle](https://www.amazon.com/dp/B0HR1BF9CG) |
| 9 | **Multi-Agent Systems** (this book) | [multi-agent-systems](https://github.com/HernanDiaz/multi-agent-systems/tree/main/en) | [Paperback](https://www.amazon.com/dp/B0HVR6QFXN) · [Kindle](https://www.amazon.com/dp/B0HVQZ46SJ) |

Did the book help you? An honest review on Amazon, even a two-line one, goes a long way in helping other readers find it: [write a review](https://www.amazon.com/review/create-review/?asin=B0HVQZ46SJ).

---

<!-- serie:fin -->

## License

This material is distributed under the [Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)](https://creativecommons.org/licenses/by-nc/4.0/) license: it can be used and adapted for teaching and study, crediting the author, but not for commercial purposes. The model used by the notebooks, Qwen3-4B-Instruct-2507, is distributed under the Apache 2.0 license.
