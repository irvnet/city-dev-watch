# Certification Challenge — Submission

**Project:** City Development Watch (Jersey City implementation)
**Live demo:** https://jc-development-watch.vercel.app · **Repo:** https://github.com/irvnet/city-dev-watch
**Try:** *What is case Z2026-0025?*

A grounded, agentic RAG assistant over Jersey City's Planning Board, Zoning Board, and Historic
Preservation Commission agendas. This document answers each Task 1–7 deliverable; code and eval
artifacts are referenced inline.

---

## Task 1 — Defining Problem, Audience, and Scope

### Problem

Neighbors and the professionals who work the development pipeline cannot easily find out what's
proposed near a given property without manually reading dozens of separate municipal board agenda
PDFs across three boards.

### Why this is a problem for this user

**Who has it:** Two groups with the same problem but different stakes. On the **personal** side:
neighbors, block/neighborhood association members, and homeowners who want to know what's being
built, demolished, or rezoned near them. On the **commercial** side: the professionals who work this
pipeline — **land-use attorneys and paralegals**, developers, investors, and the reporters who cover
them. The underlying need they all share is **reconstructing a coherent case history from agendas
that are scattered across meetings and boards** — valuable to anyone with a stake in what gets built,
personal or commercial. This first iteration serves that common need for all of them; purpose-built
tooling for the commercial side (precedent search, portfolio proximity monitoring — see Task 7) is
the natural follow-on, built on the very same case-history foundation.

**What they're trying to do:** Answer questions that range in granularity — from a single point, to
a specific case, to a whole bounded neighborhood: "what's proposed at 240 Fairmount Ave?", "was case
P2025-0032 adjourned?", "what projects are in progress in downtown Jersey City?", "are there any
six-story buildings coming to Ward C?" — and know *which* board (Planning, Zoning, or HPC) has
jurisdiction.

**How they handle it today:** The data is technically public. Each board posts agendas as PDF
attachments on the city's open-data portal. Anyone following a project has to know which of the
three boards to look at, find the right meeting, download each PDF, and read through legal/process
language
(*carried*, *adjourned*, *continued*) to piece together a single case's status — which is spread
across multiple meetings over months.

**Why that isn't good enough:** It's slow, repetitive, and error-prone. Agendas don't record final
decisions, the same case reappears across meetings under carry-overs, filenames are duplicated
across revisions, and people routinely don't know Planning vs. Zoning vs. HPC jurisdiction. The
practical effect is that "public" information is effectively inaccessible to the people it most
affects.

### Today's workflow (diagram)

![Today's manual workflow — a neighbor or professional guesses the board, hunts the meeting, downloads PDFs, decodes process language, and reassembles a case's status by hand across multiple meetings](diagrams/t1_today.png)

<sub>Diagram source: [`diagrams/t1_today.mmd`](diagrams/t1_today.mmd)</sub>

**Pain points (red):** guessing jurisdiction, decoding process language, and re-reading multiple
PDFs to reassemble one case's history.

### Evaluation question set

A 20-question usage-grounded seed list spanning address lookup, case lookup, disposition/status,
project details, agenda summary, meeting logistics, board jurisdiction, semantic area, and historic
preservation — see [`data/user_questions.json`](../data/user_questions.json). This seed set is
merged with RAGAS-generated synthetic questions into the 30-item golden set used in Task 5.

---

## Task 2 — Proposed Solution

### Solution (one sentence)

A conversational LangGraph agent that grounds answers in the Jersey City Planning, Zoning, and
Historic Preservation board agendas via hybrid retrieval and reconstructs scattered agenda mentions
into per-case histories, answering real-estate-development questions — for neighbors, and for the
attorneys, developers, and reporters who share the problem — with citations, from a phone or laptop
browser.

### Infrastructure / technology stack

![Infrastructure — user browser to Next.js on Vercel, to a LangGraph Server agent on EC2, which calls Qdrant Cloud (search_agendas), Cohere rerank, and Tavily, with traces to LangSmith](diagrams/t2_infra.png)

<sub>Diagram source: [`diagrams/t2_infra.mmd`](diagrams/t2_infra.mmd)</sub>

| Component | Choice | Why |
|-----------|--------|-----|
| LLM | `gpt-4o-mini` | Cheap, fast, strong enough for grounded extraction and synthesis over short agenda chunks. |
| LLM gateway | OpenRouter (OpenAI-compatible `base_url`) | Satisfies the gateway requirement and lets us swap providers without touching agent code. |
| Agent orchestration | LangGraph `create_agent` | Tool-calling agent with routing, memory, and a clean deploy path via LangGraph Server. |
| Tools | `search_agendas` (RAG over Qdrant), `tavily_search` | Retrieval for grounded agenda content; Tavily as a scoped fallback for live external context. |
| Embedding model | `text-embedding-3-large` | High-quality dense embeddings for municipal/legal vocabulary. |
| Vector database | Qdrant Cloud (`jc_agendas_2026`) | Persistent managed vectors; in-memory for local dev, Cloud for deploy. |
| Monitoring | LangSmith | Traces every agent/tool call for debugging (disabled during RAGAS runs). |
| Evaluation | RAGAS | RAG-specific metrics (faithfulness, context precision/recall) over a synthetic golden set. |
| User interface | Next.js on Vercel | Public, mobile-checked chat UI. |
| Deployment | EC2 + `langgraph up` (Packer AMI + Terraform); Vercel for the UI | Reproducible, split-stack deploy; managed persistence via the LangGraph API. |
| Packaging | uv | Fast, lockfile-based reproducible environments. |

### Agent workflow (diagram)

![Agent workflow — reason about scope, call search_agendas (hybrid retrieve then Cohere rerank), synthesize a grounded answer, fall back to Tavily if needed, and return a cited Markdown answer; conversation memory feeds the reasoning step](diagrams/t2_agent.png)

<sub>Diagram source: [`diagrams/t2_agent.mmd`](diagrams/t2_agent.mmd)</sub>

**Workflow explanation.** For any Jersey City board or development question, the agent calls
`search_agendas` first — it never refuses without searching. That tool runs hybrid dense+BM25
retrieval over the Qdrant corpus with a Cohere rerank and returns the top passages with source and
board metadata, so the agent can cite both the PDF and the correct jurisdiction (Planning, Zoning,
or HPC).

The agent then synthesizes a citation-bearing Markdown answer strictly from tool results. If agenda
search returns nothing useful but the question is still about JC development, it falls back to
Tavily for live context; otherwise it answers honestly that the agendas don't record the fact (e.g.
final approve/deny decisions). Conversation state is held by a memory checkpointer so follow-ups
resolve in context. The final output is a tight, bulleted answer ending with `(Source: <PDF>)` and,
where applicable, `(Case: <number>)`.

**Requirements met:** LLM gateway (OpenRouter) · memory component (LangGraph checkpointer /
`InMemorySaver`) · runs in a phone and laptop browser (Vercel, verified HTTP 200).

---

## Task 3 — Dealing with the Data

### Chunking strategy and why

`RecursiveCharacterTextSplitter`, **chunk size 750 tokens, zero overlap**
([`app/config.py`](../app/config.py)). Agendas are short, list-structured documents where each case
is a self-contained block; 750 tokens keeps a full case item (address, applicant, proposal,
variances, disposition) inside one chunk, and zero overlap avoids duplicating case entries across
chunks, which would otherwise pollute BM25 and rerank scoring. 28 unique PDFs → ~196 chunks, each
tagged with `board` and `source` metadata so answers can cite jurisdiction and file.

### Data source and external API

- **Own data (RAG):** ~28 de-duplicated 2026 agenda PDFs from the three JC boards (Planning,
  Zoning, HPC), sourced from the City of Jersey City Open Data Portal
  (data.jerseycitynj.gov). Inventoried in [`data/inventory.json`](../data/inventory.json), indexed
  into Qdrant Cloud.
- **External API (Agent):** **Tavily** search, used only when agenda retrieval returns nothing
  useful and the question still concerns JC development (e.g. official board info not in the PDFs).

**How they interact:** The agent reaches for the grounded agenda corpus first (RAG); Tavily is a
scoped fallback for live/external context, never the primary source. This keeps answers faithful to
the agendas while still handling "what does this board do?"-style questions.

---

## Task 4 — End-to-End Agentic RAG Prototype

- **Built:** LangGraph tool-calling agent (`app/agent.py`) over the Qdrant agenda corpus + Tavily,
  with a Next.js chat UI (`frontend/`).
- **Deployed to a public endpoint:** EC2 LangGraph Server (Packer AMI + Terraform, `provision/`)
  behind a Next.js frontend on Vercel — **https://jc-development-watch.vercel.app**, verified live
  (HTTP 200), phone- and laptop-checked. Deploy path documented in [`DEPLOY.md`](../DEPLOY.md).

---

## Task 5 — Evals

- **Test data set:** 30-question golden set ([`data/approved_eval_set.jsonl`](../data/approved_eval_set.jsonl))
  — 15 RAGAS-synthesized questions ([`data/synthetic_testset.jsonl`](../data/synthetic_testset.jsonl))
  merged with the user-question seed list, then culled for quality.
- **Harness:** RAGAS over the golden set — faithfulness, context precision, context recall.

### Baseline results (naive dense retrieval, k=4)

| Metric | Score |
|--------|-------|
| Faithfulness | 0.831 |
| Context precision | 0.469 |
| Context recall | 0.544 |
| Answer relevancy | null* |

\* The answer-relevancy judge metric failed/skipped in our runs (documented, not hidden); the
faithfulness + context metrics are the load-bearing signals for a grounded RAG use case.

**Conclusion:** The agent works, but the baseline eval shows **retrieval is the bottleneck** —
context precision of 0.469 means most retrieved chunks are noise. Manual spot-checks confirmed it:
wrong addresses retrieved, exact case numbers missed. Faithfulness was already decent (0.831)
because the model refuses well when context is thin. This pointed the improvement work at retrieval,
not prompting — see Task 6.

---

## Task 6 — Improving the Prototype

### Advanced retriever + why

**Ensemble hybrid retrieval (70% dense / 30% BM25) + Cohere `rerank-v3.5` (top_n=4)**
([`app/retriever.py`](../app/retriever.py)). Dense embeddings miss exact tokens that matter here —
addresses (`391 Fairmount`), case numbers (`Z2026-0025`), and typos — so BM25 covers lexical
matches while the reranker restores precision on the merged candidate set.

### Advanced vs. baseline (table)

| Config | Faithfulness | Context precision | Context recall |
|--------|-------------|-------------------|----------------|
| Baseline (naive dense k=4) | 0.831 | 0.469 | 0.544 |
| **Ensemble + Cohere rerank** | **0.906** | **0.826** | **0.842** |

Retrieval was indeed the lever: **+7.5 pts faithfulness, +36 pts context precision, +30 pts context
recall.** ([`data/baseline_scores.json`](../data/baseline_scores.json) vs
[`data/advanced_scores.json`](../data/advanced_scores.json)).

### Second improvement + hard evidence

We then changed a **second** piece — the system prompt — tightening citation requirements
(`RAG_PROMPT_V2`) on top of the advanced retriever, and evaluated it:

| Config | Faithfulness | Context precision | Context recall |
|--------|-------------|-------------------|----------------|
| Advanced retriever (v1 prompt) | 0.906 | 0.826 | 0.842 |
| Advanced + tightened prompt (v2) | 0.721 | 0.829 | 0.842 |

**Result: the tighter prompt *hurt* faithfulness** (0.906 → 0.721) while retrieval stayed flat —
the model cited wrong PDF filenames to satisfy the stricter citation format
([`data/prompt_tight_scores.json`](../data/prompt_tight_scores.json)). This is a valid, evidence-backed
finding: we **ship the advanced retriever with the v1 prompt** and do *not* deploy v2. Negative
results are evidence — the eval harness caught a regression before it reached users.

---

## Task 7 — Next Steps

**Keep for Demo Day:**
- The **hybrid retriever + Cohere rerank** — it's the measured win and the core of answer quality.
- The **split deploy** (EC2 LangGraph Server + Vercel UI) and RAGAS harness as a regression gate.
- The **search-first, board-aware, citation-bearing** agent contract — search before refusing,
  cite the PDF and jurisdiction, and never assert a decision the agendas don't record.

**The headline next step — the case graph (non-deterministic assembly):**

The differentiated capability is not retrieval (that's table-stakes and what got graded) but
turning unstructured agenda PDFs into **structured case histories**. A Pydantic-schema LLM
extraction pass ([`app/extract.py`](../app/extract.py)) pulls per-meeting observations — case
number, address, applicant, **attorney**, relief/variances, disposition — out of each agenda, and an
assembly step ([`app/cases.py`](../app/cases.py)) stitches them into a per-case timeline across
every meeting. This is what lets the app answer "what happened to this case across all its
hearings" — something raw RAG structurally cannot, because a case's story is split across documents.
The *extraction* is non-deterministic (LLM); the *queries over the resulting graph* are
deterministic, so they don't hallucinate. This pipeline is **built and committed on the
`feat/case-graph` branch** and is next up to merge, deploy, and evaluate.

**The paying expansion audience — land-use attorneys & paralegals:**

Because the case graph reconstructs history that's useful to *everyone* tracking the pipeline,
attorneys and paralegals already benefit from the initial iteration — they can look up cases and
agendas like any other user. The specialized layer on top is a **precedent-search** capability built
for them: `precedent_search` ([`app/agent.py`](../app/agent.py)) filters cases by **attorney**,
relief type, board, and status, and reports carry counts — answering "which c-variance cases has the
Zoning Board heard, who represented them, and how many times were they carried?" The shared
case-history foundation ships for all users; the attorney-specific tooling is the natural,
higher-willingness-to-pay expansion built directly on it.

**Near-term build (~3–4 days) — geospatial proximity + a portfolio-monitoring harness:**

Observed usage already spans a *range of geographic granularity* — from a single address, to a case
number, to a bounded neighborhood ("what's in progress in downtown?"). Neighborhood-scale queries
work today as semantic-area retrieval; the next rung is true **address-radius proximity** ("any
projects within 500 ft of this property?"), which the system cannot do today because addresses are
stored as text with no coordinates. This is small and attainable given the corpus size: batch-geocode
each case's address to lat/long (free US Census geocoder) and store it on the case graph, then add a
`nearby_projects(address, radius)` tool that geocodes the query address and filters by haversine
distance — no spatial database needed at a few hundred points.

On top of that sits the highest-value attorney feature: a **portfolio-monitoring harness**. Given a
list of a firm's client properties, run proximity search across all of them and layer a
**non-deterministic LLM pass over each nearby project's pre-assembled case history** to flag issues
that could affect a client — a new height variance next door, a demolition, a use change. Because the
case histories are built *proactively*, this runs as standing monitoring, not a one-off lookup: the
deterministic layer (geocode + radius) finds what's near; the non-deterministic layer (issue-spotting
over case histories) decides what matters. *Not yet built — roadmap.*

**Other change / improve:**
- **Populate answer relevancy** — re-run RAGAS with tracing disabled so the judge metric completes;
  it's the one hole in the eval table.
- **Durable memory** — replace the in-process checkpointer with the managed LangGraph persistence
  everywhere for real multi-session history.
- **Corpus freshness & scale** — automated agenda ingestion on a schedule, and backfill to prior
  years / additional cities (the project is deliberately city-agnostic).
- **Productize the roadmap** — address-based alerts, a map view, and per-case notifications, which
  are the features users actually asked for.
