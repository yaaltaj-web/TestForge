from dataclasses import dataclass

from fastapi import Depends, HTTPException, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.service import AuthService
from app.core.database import get_db
from app.core.security import TokenClaims, TokenError, create_access_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedContext:
    """Resolved user and token metadata for authenticated requests."""

    user: User
    token: str
    claims: TokenClaims


def get_auth_context(
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedContext:
    """Validate Bearer JWT, enforce 30-min inactivity expiry, and refresh sliding token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        claims = AuthService.verify_token(token)
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, claims.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Slide the 30-minute inactivity window on active authenticated requests (NFR-2)
    refreshed_token = create_access_token(user_id=user.id, role=user.role)
    response.headers["X-Access-Token"] = refreshed_token

    return AuthenticatedContext(user=user, token=token, claims=claims)


def get_current_user(
    auth_ctx: AuthenticatedContext = Depends(get_auth_context),
) -> User:
    """FastAPI dependency returning the authenticated User model."""
    return auth_ctx.user
