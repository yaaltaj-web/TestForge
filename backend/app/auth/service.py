from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.core.security import (
    TokenClaims,
    TokenError,
    create_access_token,
    decode_access_token,
    revocation_store,
)


class AuthConflictError(Exception):
    """Raised when registering with an email that is already in use."""


class AuthCredentialsError(Exception):
    """Raised when login credentials are invalid."""


class AuthValidationError(Exception):
    """Raised when a domain-level password or profile check fails."""


class UserNotFoundError(Exception):
    """Raised when an authenticated user record does not exist."""


@dataclass(frozen=True)
class AuthResult:
    """Result returned by AuthService registration and login operations."""

    user: User
    token: str


class AuthService:
    """Business logic for user authentication and profile management (F1)."""

    @staticmethod
    def register(db: Session, name: str, email: str, password: str) -> AuthResult:
        """Create a new user account, hash password with bcrypt, and issue a JWT."""
        normalized_email = email.strip().lower()
        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            raise AuthConflictError("Email already in use")

        user = User(name=name.strip(), email=normalized_email, role="user")
        user.hash_password(password)
        db.add(user)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AuthConflictError("Email already in use") from exc
        db.refresh(user)

        token = create_access_token(user_id=user.id, role=user.role)
        return AuthResult(user=user, token=token)

    @staticmethod
    def login(db: Session, email: str, password: str) -> AuthResult:
        """Verify credentials and return user + JWT, or raise generic AuthCredentialsError."""
        normalized_email = email.strip().lower()
        user = db.scalar(select(User).where(User.email == normalized_email))
        if user is None or not user.verify_password(password):
            # Generic message prevents user enumeration (Sequence Diagram 1, FR-2)
            raise AuthCredentialsError("Invalid email or password")

        token = create_access_token(user_id=user.id, role=user.role)
        return AuthResult(user=user, token=token)

    @staticmethod
    def update_profile(db: Session, user_id: int, name: str) -> User:
        """Update the authenticated user's display name."""
        user = db.get(User, user_id)
        if user is None:
            raise UserNotFoundError("User not found")
        user.name = name.strip()
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def change_password(
        db: Session,
        user_id: int,
        current_password: str,
        new_password: str,
    ) -> None:
        """Verify the current password and store the new bcrypt-hashed password."""
        user = db.get(User, user_id)
        if user is None:
            raise UserNotFoundError("User not found")
        if not user.verify_password(current_password):
            raise AuthValidationError("Current password is incorrect")
        if current_password == new_password:
            raise AuthValidationError("New password must differ from the current password")

        user.hash_password(new_password)
        db.commit()

    @staticmethod
    def verify_token(token: str) -> TokenClaims:
        """Verify a JWT access token and return its claims."""
        return decode_access_token(token)

    @staticmethod
    def logout(token: str) -> None:
        """Revoke the current JWT so it cannot be reused before its 30-min expiry."""
        try:
            claims = decode_access_token(token)
        except TokenError:
            return
        revocation_store.revoke(claims.jti, claims.exp)
