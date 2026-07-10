#!/usr/bin/env python3
"""Pre-index agenda chunks into Qdrant Cloud before EC2 deploy.

Run locally with QDRANT_URL + QDRANT_API_KEY in .env:
    uv run python scripts/index_corpus.py
"""

from app.config import load_env
from app.index import build_vector_store
from app.ingest import build_chunks


def main() -> None:
    load_env()
    chunks = build_chunks()
    print(f"Indexing {len(chunks)} chunks into Qdrant...")
    build_vector_store(chunks)
    print("Done.")


if __name__ == "__main__":
    main()
