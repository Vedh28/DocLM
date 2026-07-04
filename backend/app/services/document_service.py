from __future__ import annotations

from uuid import UUID

from app.domain.models import Document
from app.domain.repositories import DocumentRepository


class DocumentService:
    def __init__(self, documents: DocumentRepository) -> None:
        self.documents = documents

    def register_upload(self, user_id: UUID, filename: str, mime_type: str) -> Document:
        document = Document(user_id=user_id, filename=filename, mime_type=mime_type)
        return self.documents.create(document)

    def list_documents(self, user_id: UUID | None = None) -> list[Document]:
        return self.documents.list(user_id)

    def get_document(self, document_id: UUID) -> Document | None:
        return self.documents.get(document_id)

    def delete_document(self, document_id: UUID) -> None:
        self.documents.delete(document_id)

    def reindex_document(self, document: Document) -> dict[str, object]:
        return {"document_id": str(document.id), "status": "queued"}
