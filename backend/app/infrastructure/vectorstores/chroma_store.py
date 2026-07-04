from __future__ import annotations

from pathlib import Path

import chromadb


class ChromaVectorStore:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.path))
        self.collection = self.client.get_or_create_collection(name="document_chunks")

    def upsert(self, chunk_id: str, document_id: str, text: str, embedding: list[float], metadata: dict[str, object]) -> None:
        self.collection.upsert(
            ids=[chunk_id],
            documents=[text],
            embeddings=[embedding],
            metadatas=[{"document_id": document_id, **metadata}],
        )

    def query(self, text: str, embedding: list[float], top_k: int = 5, where: dict[str, object] | None = None) -> list[dict[str, object]]:
        kwargs = {"query_embeddings": [embedding], "n_results": top_k}
        if where:
            kwargs["where"] = where
        result = self.collection.query(**kwargs)
        items: list[dict[str, object]] = []
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        for index, chunk_id in enumerate(ids):
            items.append(
                {
                    "chunk_id": chunk_id,
                    "text": documents[index] if index < len(documents) else "",
                    "metadata": metadatas[index] if index < len(metadatas) else {},
                    "distance": distances[index] if index < len(distances) else None,
                }
            )
        return items

