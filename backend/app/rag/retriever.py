"""Поиск релевантных требований под фрагмент документа (retrieval-часть RAG)."""

from app.config import TOP_K
from app.rag.indexer import get_embedder, get_collection


def find_relevant_requirements(chunk: str, top_k: int = TOP_K) -> list[dict]:
    """Возвращает top_k требований, ближайших по смыслу к фрагменту документа."""
    embedder = get_embedder()
    collection = get_collection()

    query_vector = embedder.encode([f"query: {chunk}"]).tolist()
    results = collection.query(query_embeddings=query_vector, n_results=top_k)

    found = []
    for i in range(len(results["ids"][0])):
        found.append(
            {
                "id": results["ids"][0][i],
                "text": results["documents"][0][i],
                "source": results["metadatas"][0][i]["source"],
                "distance": results["distances"][0][i],
            }
        )
    return found
