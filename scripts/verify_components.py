#!/usr/bin/env python3
"""Step-by-step backend verification. Run one layer at a time before deploy.

Usage:
    uv run python scripts/verify_components.py          # all steps
    uv run python scripts/verify_components.py --step 3 # single step
    uv run python scripts/verify_components.py --list   # show steps
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

# Allow `uv run python scripts/verify_components.py` from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

STEPS = [
    ("env", "Environment & API keys"),
    ("inventory", "Inventory + PDF corpus"),
    ("chunks", "Chunking"),
    ("qdrant", "Qdrant connection & collection"),
    ("retriever", "Ensemble + Cohere rerank retrieval"),
    ("agent", "Agent end-to-end answer"),
    ("graph", "LangGraph graph export"),
]


def _ok(msg: str) -> None:
    print(f"  PASS  {msg}")


def _fail(msg: str) -> None:
    print(f"  FAIL  {msg}")
    raise SystemExit(1)


def _warn(msg: str) -> None:
    print(f"  WARN  {msg}")


def step_env() -> None:
    from app.config import load_env

    load_env()
    required = ["OPENAI_API_KEY", "COHERE_API_KEY", "TAVILY_API_KEY"]
    optional = ["QDRANT_URL", "QDRANT_API_KEY"]

    for key in required:
        if os.environ.get(key):
            _ok(f"{key} is set")
        else:
            _fail(f"{key} is missing — add to .env")

    qdrant_ready = all(os.environ.get(k) for k in optional)
    if qdrant_ready:
        _ok("Qdrant Cloud creds present (deploy-ready)")
    else:
        _warn("QDRANT_URL/API_KEY missing — local will use in-memory Qdrant")


def step_inventory() -> None:
    from app.config import DATA_DIR, INVENTORY_PATH, load_env
    from app.ingest import ensure_pdf, load_inventory

    load_env()
    inventory = load_inventory()
    _ok(f"inventory.json: {len(inventory)} agenda rows")

    missing = 0
    for row in inventory:
        try:
            ensure_pdf(row)
        except Exception as exc:
            _fail(f"PDF download failed for {row.get('title')}: {exc}")
        path = ensure_pdf(row)
        if not path.exists():
            missing += 1

    if missing:
        _fail(f"{missing} PDFs missing after download")
    _ok(f"all {len(inventory)} PDFs on disk under {DATA_DIR}")


def step_chunks() -> None:
    from app.config import load_env
    from app.ingest import build_chunks

    load_env()
    chunks = build_chunks()
    if len(chunks) < 100:
        _fail(f"expected ~196 chunks, got {len(chunks)}")
    boards = {c.metadata.get("board") for c in chunks}
    _ok(f"{len(chunks)} chunks across boards: {sorted(boards)}")


def step_qdrant() -> None:
    from app.config import COLLECTION_NAME, load_env, qdrant_kwargs
    from app.index import _collection_has_points, build_vector_store
    from app.ingest import build_chunks

    load_env()
    kwargs = qdrant_kwargs()
    if "url" not in kwargs:
        _warn("in-memory Qdrant — indexing fresh (not deploy config)")
        chunks = build_chunks()
        vs = build_vector_store(chunks)
        _ok(f"in-memory collection created with {len(chunks)} chunks")
        return

    _ok(f"Qdrant URL configured: {kwargs['url'][:40]}...")
    if _collection_has_points():
        _ok(f"collection '{COLLECTION_NAME}' has indexed points — boot will skip embed")
    else:
        _warn(f"collection '{COLLECTION_NAME}' empty — run: uv run python scripts/index_corpus.py")


def step_retriever() -> None:
    from app.config import load_env
    from app.index import build_vector_store
    from app.ingest import build_chunks
    from app.retriever import build_advanced_retriever

    load_env()
    query = "Z2026-0025"
    chunks = build_chunks()
    vs = build_vector_store(chunks)
    retriever = build_advanced_retriever(chunks, vs)

    t0 = time.perf_counter()
    docs = retriever.invoke(query)
    elapsed = time.perf_counter() - t0

    if not docs:
        _fail("retriever returned 0 docs for Z2026-0025")
    if len(docs) > 4:
        _fail(f"expected top_n=4, got {len(docs)}")

    sources = [d.metadata.get("source", "?") for d in docs]
    _ok(f"returned {len(docs)} docs in {elapsed:.1f}s")
    for i, src in enumerate(sources, 1):
        print(f"        [{i}] {src}")


def step_agent() -> None:
    from app.bootstrap import build_compiled_agent

    agent = build_compiled_agent()
    query = "What is case Z2026-0025?"
    config = {"configurable": {"thread_id": "verify-smoke"}}

    t0 = time.perf_counter()
    result = agent.invoke(
        {"messages": [{"role": "user", "content": query}]},
        config,
    )
    elapsed = time.perf_counter() - t0
    answer = result["messages"][-1].content

    if not answer or len(answer) < 20:
        _fail("agent returned empty or trivial answer")
    if "Z2026-0025" not in answer and "0025" not in answer:
        _warn("answer may not reference the case number — review manually")

    _ok(f"agent answered in {elapsed:.1f}s ({len(answer)} chars)")
    print(f"        preview: {answer[:200]}...")


def step_graph() -> None:
    from app.graph import graph

    if type(graph).__name__ != "CompiledStateGraph":
        _fail(f"expected CompiledStateGraph, got {type(graph).__name__}")

    nodes = list(graph.get_graph().nodes.keys())
    for expected in ("model", "tools"):
        if expected not in nodes:
            _fail(f"missing node '{expected}' in graph: {nodes}")
    _ok(f"graph compiled with nodes: {nodes}")


RUNNERS = {
    "env": step_env,
    "inventory": step_inventory,
    "chunks": step_chunks,
    "qdrant": step_qdrant,
    "retriever": step_retriever,
    "agent": step_agent,
    "graph": step_graph,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", type=int, help="Run a single step (1-7)")
    parser.add_argument("--list", action="store_true", help="List steps")
    args = parser.parse_args()

    if args.list:
        for i, (key, label) in enumerate(STEPS, 1):
            print(f"  {i}. {key:12} {label}")
        return

    if args.step:
        if not 1 <= args.step <= len(STEPS):
            _fail(f"--step must be 1-{len(STEPS)}")
        key, label = STEPS[args.step - 1]
        print(f"\n=== Step {args.step}: {label} ===")
        RUNNERS[key]()
        print(f"\nStep {args.step} complete.\n")
        return

    print("City Development Watch — component verification\n")
    for i, (key, label) in enumerate(STEPS, 1):
        print(f"=== Step {i}: {label} ===")
        RUNNERS[key]()
        print()
    print("All steps passed.")


if __name__ == "__main__":
    main()
