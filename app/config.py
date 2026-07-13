import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "agendas"
INVENTORY_PATH = ROOT / "data" / "inventory.json"
CASES_PATH = ROOT / "data" / "cases.json"
COLLECTION_NAME = "jc_agendas_2026"

CHUNK_SIZE = 750
CHUNK_OVERLAP = 0
EMBEDDING_MODEL = "text-embedding-3-large"
LLM_MODEL = "gpt-4o-mini"
EXTRACT_MODEL = os.environ.get("EXTRACT_MODEL", "gpt-4o-mini")


def load_env() -> None:
    """Load .env — supports both `export KEY=val` (notebook) and `KEY=val` (systemd)."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ")
        key, _, val = line.partition("=")
        key = key.strip()
        if not key:
            continue
        os.environ.setdefault(key, val.strip().strip('"').strip("'"))


def qdrant_kwargs() -> dict:
    """In-memory for local dev; Qdrant Cloud when URL + API key are set."""
    url = os.environ.get("QDRANT_URL")
    api_key = os.environ.get("QDRANT_API_KEY")
    if url and api_key:
        return {"url": url, "api_key": api_key}
    return {"location": ":memory:"}
