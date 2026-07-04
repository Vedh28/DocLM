from pydantic import BaseModel


class DocumentResponse(BaseModel):
    id: str
    filename: str
    mime_type: str
    status: str


class DocumentSearchRequest(BaseModel):
    query: str
    top_k: int = 5

