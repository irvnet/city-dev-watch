import logging

from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from app.config import COLLECTION_NAME, EMBEDDING_MODEL, qdrant_kwargs

logger = logging.getLogger(__name__)


def _collection_has_points() -> bool:
    """True when Qdrant Cloud already holds indexed chunks (skip re-embed on boot)."""
    kwargs = qdrant_kwargs()
    if "url" not in kwargs:
        return False
    try:
        client = QdrantClient(url=kwargs["url"], api_key=kwargs.get("api_key"))
        info = client.get_collection(COLLECTION_NAME)
        return info.points_count > 0
    except Exception:
        return False


def build_vector_store(chunks: list[Document]) -> QdrantVectorStore:
    embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)
    kwargs = qdrant_kwargs()

    if _collection_has_points():
        logger.info("Using existing Qdrant collection %s", COLLECTION_NAME)
        return QdrantVectorStore.from_existing_collection(
            embedding=embeddings,
            collection_name=COLLECTION_NAME,
            **kwargs,
        )

    logger.info("Creating Qdrant collection %s (%d chunks)", COLLECTION_NAME, len(chunks))
    return QdrantVectorStore.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        **kwargs,
    )
