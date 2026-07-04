from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4


@dataclass
class UserEntity:
    email: str
    password_hash: str
    role: str = "user"
    is_active: bool = True
    id: UUID = field(default_factory=uuid4)
    created_at: datetime | None = None

