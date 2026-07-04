from __future__ import annotations

from uuid import UUID

from app.core.security import create_access_token, hash_password, verify_password
from app.domain.models import User
from app.domain.repositories import UserRepository


class AuthService:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def signup(self, email: str, password: str, full_name: str | None = None) -> tuple[User, str]:
        if self.users.get_by_email(email):
            raise ValueError("Email already exists")
        user = User(email=email, password_hash=hash_password(password), full_name=full_name)
        self.users.create(user)
        return user, create_access_token(str(user.id))

    def login(self, email: str, password: str) -> tuple[User, str]:
        user = self.users.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise ValueError("Invalid credentials")
        return user, create_access_token(str(user.id))

    def get_profile(self, user_id: UUID) -> User:
        user = self.users.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")
        return user

    def update_profile(self, user_id: UUID, full_name: str | None = None) -> User:
        user = self.get_profile(user_id)
        user.full_name = full_name if full_name is not None else user.full_name
        return user
