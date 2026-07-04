from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.deps import get_current_user, get_document_service
from app.application.container import container
from app.schemas.documents import DocumentResponse, DocumentSearchRequest

router = APIRouter()


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    document_service=Depends(get_document_service),
) -> DocumentResponse:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Only administrators can upload documents."
        )
    content = await file.read()
    document = document_service.register_upload(
        current_user.id,
        file.filename or "document",
        file.content_type or "application/octet-stream",
    )
    container.rag_service.ingest(current_user.id, document.id, document.filename, document.mime_type, content)
    return DocumentResponse(id=str(document.id), filename=document.filename, mime_type=document.mime_type, status=document.status)


@router.get("", response_model=list[DocumentResponse])
def list_documents(current_user=Depends(get_current_user), document_service=Depends(get_document_service)) -> list[DocumentResponse]:
    documents = document_service.list_documents(current_user.id)
    return [
        DocumentResponse(id=str(document.id), filename=document.filename, mime_type=document.mime_type, status=document.status)
        for document in documents
    ]


@router.post("/search")
def search_documents(payload: DocumentSearchRequest, current_user=Depends(get_current_user)) -> dict[str, object]:
    _ = current_user
    return {
        "query": payload.query,
        "results": container.rag_service.search(payload.query, payload.top_k),
        "message": "Semantic search is backed by ChromaDB with deterministic embeddings.",
    }


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    current_user=Depends(get_current_user),
    document_service=Depends(get_document_service),
) -> DocumentResponse:
    document = document_service.get_document(UUID(document_id))
    if document is None or document.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentResponse(id=str(document.id), filename=document.filename, mime_type=document.mime_type, status=document.status)


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    current_user=Depends(get_current_user),
    document_service=Depends(get_document_service),
) -> dict[str, str]:
    document = document_service.get_document(UUID(document_id))
    if document is None or document.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    document_service.delete_document(document.id)
    return {"status": "deleted"}


@router.post("/{document_id}/reindex")
def reindex_document(
    document_id: str,
    current_user=Depends(get_current_user),
    document_service=Depends(get_document_service),
) -> dict[str, object]:
    document = document_service.get_document(UUID(document_id))
    if document is None or document.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return document_service.reindex_document(document)
