from __future__ import annotations

from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from app.infrastructure.embeddings import EmbeddingService
from app.infrastructure.vectorstores.chroma_store import ChromaVectorStore


class RagService:
    def __init__(self, vector_store_path: str) -> None:
        self.embedding_service = EmbeddingService()
        self.vector_store = ChromaVectorStore(vector_store_path)

    def extract_text(self, filename: str, content_type: str, data: bytes) -> str:
        suffix = Path(filename).suffix.lower()
        if suffix == ".pdf" or content_type == "application/pdf":
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if suffix == ".docx" or content_type in {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }:
            try:
                from docx import Document as DocxDocument
            except ModuleNotFoundError:
                return data.decode("utf-8", errors="ignore")

            document = DocxDocument(BytesIO(data))
            return "\n".join(paragraph.text for paragraph in document.paragraphs)
        return data.decode("utf-8", errors="ignore")

    def chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 150) -> list[str]:
        normalized = " ".join(text.split())
        if not normalized:
            return []
        chunks: list[str] = []
        start = 0
        while start < len(normalized):
            end = min(len(normalized), start + chunk_size)
            chunks.append(normalized[start:end])
            if end == len(normalized):
                break
            start = max(0, end - overlap)
        return chunks

    def ingest(self, user_id: UUID, document_id: UUID, filename: str, content_type: str, data: bytes) -> list[str]:
        text = self.extract_text(filename, content_type, data)
        chunks = self.chunk_text(text)
        chunk_ids: list[str] = []
        for index, chunk in enumerate(chunks):
            chunk_id = str(uuid4())
            embedding = self.embedding_service.embed(chunk)
            self.vector_store.upsert(
                chunk_id,
                str(document_id),
                chunk,
                embedding,
                {"chunk_index": index, "filename": filename, "user_id": str(user_id)},
            )
            chunk_ids.append(chunk_id)
        return chunk_ids

    def search(self, user_id: UUID, query: str, top_k: int = 5) -> list[dict[str, object]]:
        embedding = self.embedding_service.embed(query)
        # Search all corporate documents in the database (since only admins can upload them)
        return self.vector_store.query(query, embedding, top_k)
