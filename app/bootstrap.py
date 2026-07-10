"""Shared startup: load env, build retriever stack, compile agent."""

from __future__ import annotations

import logging
from functools import lru_cache

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_retriever():
    """Lazy retriever stack — defers PDF download until first query (LangGraph container startup)."""
    from app.config import load_env
    from app.index import build_vector_store
    from app.ingest import build_chunks
    from app.retriever import build_advanced_retriever

    load_env()

    logger.info("Bootstrap: building chunks from agenda PDFs...")
    chunks = build_chunks()
    logger.info("Bootstrap: %d chunks", len(chunks))

    logger.info("Bootstrap: connecting to Qdrant...")
    vector_store = build_vector_store(chunks)

    logger.info("Bootstrap: ensemble + Cohere rerank retriever...")
    return build_advanced_retriever(chunks, vector_store)


@lru_cache(maxsize=1)
def build_compiled_agent():
    """Eager agent — used by FastAPI lifespan (warm on startup)."""
    from app.agent import build_agent

    logger.info("Bootstrap: creating agent...")
    return build_agent(get_retriever())
