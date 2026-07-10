from langchain_classic.retrievers import ContextualCompressionRetriever, EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_cohere import CohereRerank
from langchain_qdrant import QdrantVectorStore


def build_advanced_retriever(
    chunks: list[Document],
    vector_store: QdrantVectorStore,
) -> ContextualCompressionRetriever:
    bm25 = BM25Retriever.from_documents(chunks, k=10)
    dense = vector_store.as_retriever(search_kwargs={"k": 10})
    ensemble = EnsembleRetriever(retrievers=[dense, bm25], weights=[0.7, 0.3])
    return ContextualCompressionRetriever(
        base_compressor=CohereRerank(model="rerank-v3.5", top_n=4),
        base_retriever=ensemble,
    )
