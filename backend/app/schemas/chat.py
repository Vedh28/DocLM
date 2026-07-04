from pydantic import BaseModel


class ChatMessageCreate(BaseModel):
    content: str


class ChatMessageResponse(BaseModel):
    id: str
    role: str
    content: str


class ChatSessionCreate(BaseModel):
    title: str | None = None
    provider: str | None = None
    model: str | None = None


class ChatSessionResponse(BaseModel):
    id: str
    title: str | None = None
    provider: str
    model: str

