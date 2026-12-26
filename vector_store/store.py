"""
VectorStore — Per-session ChromaDB vector store with lazy initialization,
semantic search, reset, and stats capabilities.

Uses ChromaDB's lightweight ONNX DefaultEmbeddingFunction (all-MiniLM-L6-v2)
instead of PyTorch/sentence-transformers, keeping Docker images small and
cold starts fast on Render, Railway, Fly.io, and Streamlit Cloud.
"""

from uuid import uuid4
from weakref import finalize
import chromadb
from chromadb.utils import embedding_functions

_chroma_client = None
_embedding_fn = None


def _get_client():
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.EphemeralClient()
    return _chroma_client


def _get_embedding_fn():
    global _embedding_fn
    if _embedding_fn is None:
        _embedding_fn = embedding_functions.DefaultEmbeddingFunction()
    return _embedding_fn


def _drop_collection(client, name):
    try:
        client.delete_collection(name=name)
    except Exception:
        pass  # Already gone, or Chroma has shut down.


class VectorStore:
    """
    Per-session ChromaDB collection for embedding and retrieving source chunks.
    Each instance gets its own unique collection name to prevent cross-user leakage.
    """

    def __init__(self, session_id: str | None = None):
        prefix = session_id or uuid4().hex
        self.collection_name = f"session_{prefix}"
        self._collection = None
        self._cleanup = None
        self._doc_count = 0

    def _ensure_collection(self):
        """Lazily get or create the session collection."""
        if self._collection is None:
            client = _get_client()
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=_get_embedding_fn(),
            )
            self._cleanup = finalize(self, _drop_collection, client, self.collection_name)
        return self._collection

    def embed_sources(self, sources: list[dict]) -> int:
        """
        Chunk, embed, and store a list of source dicts.

        Returns:
            Number of chunks stored.
        """
        if not sources:
            return 0

        collection = self._ensure_collection()
        texts, ids, metadatas = [], [], []

        for i, source in enumerate(sources):
            content = (source.get("content", "") or "").strip()
            if not content:
                continue

            size = 900 if source.get("page") else 500
            chunks = _split_into_chunks(content, chunk_size=size, overlap=size // 10)
            for j, chunk in enumerate(chunks):
                chunk_id = f"{self.collection_name}_{self._doc_count + len(texts)}_{i}_{j}"
                texts.append(chunk)
                ids.append(chunk_id)
                metadatas.append({
                    "page": source.get("page", 0),
                    "source": source.get("url", ""),
                    "title": source.get("title", "Untitled"),
                    "credibility_score": str(source.get("credibility_score", 0)),
                })

        if not texts:
            return 0

        collection.add(
            documents=texts,
            ids=ids,
            metadatas=metadatas,
        )

        self._doc_count += len(texts)
        return len(texts)

    def semantic_search(self, query: str, k: int = 5) -> list[dict]:
        """
        Retrieve k most semantically relevant chunks for a query.
        """
        try:
            collection = self._ensure_collection()
            count = collection.count()
            if count == 0:
                return []

            k = min(k, count)
            results = collection.query(
                query_texts=[query],
                n_results=k,
            )

            chunks = []
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            for doc, meta in zip(docs, metas):
                chunks.append({
                    "text": doc,
                    "page": meta.get("page", 0),
                    "source": meta.get("source", ""),
                    "title": meta.get("title", ""),
                    "credibility_score": float(meta.get("credibility_score", 0)),
                })
            return chunks

        except Exception as exc:
            print(f"[VectorStore] semantic_search error: {exc}")
            return []

    def reset(self) -> None:
        """Delete the current collection and reset state."""
        if self._cleanup:
            self._cleanup()
            self._cleanup = None
        self._doc_count = 0
        self._collection = None

    def get_stats(self) -> dict:
        """Return stats about the current collection."""
        try:
            if self._collection is None:
                count = 0
            else:
                count = self._collection.count()
        except Exception:
            count = 0
        return {
            "collection_name": self.collection_name,
            "embedded_chunks": count,
        }


def _split_into_chunks(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Character-based chunker with overlap."""
    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start += step
    return chunks
