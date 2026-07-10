import json
import logging
import re
import time
from pathlib import Path

import fitz
import requests
import tiktoken
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CHUNK_OVERLAP, CHUNK_SIZE, DATA_DIR, INVENTORY_PATH, ROOT

logger = logging.getLogger(__name__)


def load_inventory() -> list[dict]:
    return json.loads(INVENTORY_PATH.read_text())


def _safe_filename(title: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", title)


def ensure_pdf(row: dict) -> Path | None:
    """Return local PDF path; download from inventory URL if missing. None if unavailable."""
    if row.get("path"):
        path = ROOT / row["path"]
        if path.exists():
            return path

    board_dir = DATA_DIR / row["board"]
    board_dir.mkdir(parents=True, exist_ok=True)
    out = board_dir / _safe_filename(row["title"])
    if out.exists():
        return out

    try:
        resp = requests.get(row["url"], timeout=60)
        resp.raise_for_status()
        out.write_bytes(resp.content)
        time.sleep(0.5)
        return out
    except requests.RequestException as exc:
        logger.warning("Skipping %s — download failed: %s", row.get("title"), exc)
        return None


def extract_text(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as doc:
        return "\n".join(page.get_text() for page in doc)


def build_chunks(inventory: list[dict] | None = None) -> list[Document]:
    inventory = inventory or load_inventory()
    enc = tiktoken.get_encoding("cl100k_base")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=lambda t: len(enc.encode(t)),
    )

    docs: list[Document] = []
    for row in inventory:
        pdf_path = ensure_pdf(row)
        if pdf_path is None:
            continue
        text = extract_text(pdf_path)
        docs.append(
            Document(
                page_content=text,
                metadata={"board": row["board"], "source": row["title"]},
            )
        )

    chunks = splitter.split_documents(docs)
    return chunks
