"""Индексация требований в векторную базу Chroma.

Эмбеддер и клиент Chroma — тяжёлые объекты (модель грузится в память),
поэтому держим их как ленивые синглтоны на уровне процесса: один раз
загрузили при первом обращении, дальше переиспользуем на все запросы API.
"""

import json
import logging
import threading

import chromadb
from sentence_transformers import SentenceTransformer

from app.config import (
    REQUIREMENTS_PATH,
    CHROMA_DIR,
    COLLECTION_NAME,
    EMBEDDING_MODEL,
)

logger = logging.getLogger(__name__)

_embedder = None
_chroma_client = None
_lock = threading.Lock()


def get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        with _lock:
            if _embedder is None:
                logger.info("Загружаю модель эмбеддингов %s...", EMBEDDING_MODEL)
                _embedder = SentenceTransformer(EMBEDDING_MODEL)
    return _embedder


def get_chroma_client() -> chromadb.ClientAPI:
    global _chroma_client
    if _chroma_client is None:
        with _lock:
            if _chroma_client is None:
                _chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _chroma_client


def load_requirements() -> list[dict]:
    with open(REQUIREMENTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def build_index(force: bool = False) -> int:
    """Строит (или пересобирает) индекс требований.

    Возвращает число проиндексированных требований. При force=False
    не трогает уже существующую коллекцию — вызывается безопасно
    при каждом старте приложения.
    """
    client = get_chroma_client()
    existing = [getattr(c, "name", c) for c in client.list_collections()]

    if COLLECTION_NAME in existing:
        if not force:
            collection = client.get_collection(COLLECTION_NAME)
            return collection.count()
        client.delete_collection(COLLECTION_NAME)

    requirements = load_requirements()
    embedder = get_embedder()
    collection = client.create_collection(COLLECTION_NAME)

    ids = [r["id"] for r in requirements]
    texts = [r["text"] for r in requirements]
    metadatas = [
        {
            "source": r["source"],
            "applicability": r["applicability"],
            "evidence_hint": r["evidence_hint"],
        }
        for r in requirements
    ]

    # e5-модели требуют префикс "passage: " для индексируемых текстов
    # и "query: " для поисковых запросов (см. retriever.py) — это
    # не опечатка, а требование самой модели для качественного поиска.
    vectors = embedder.encode([f"passage: {t}" for t in texts]).tolist()

    collection.add(ids=ids, embeddings=vectors, documents=texts, metadatas=metadatas)
    logger.info("Индекс требований построен: %d записей.", len(ids))
    return len(ids)


def get_collection():
    client = get_chroma_client()
    names = [getattr(c, "name", c) for c in client.list_collections()]
    if COLLECTION_NAME not in names:
        build_index()
    return client.get_collection(COLLECTION_NAME)
