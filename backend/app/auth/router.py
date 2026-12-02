from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import AuthenticatedContext, get_auth_context, get_current_user
from app.auth.models import User
from app.auth.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UpdateProfileRequest,
    UserOut,
)
from app.auth.service import (
    AuthConflictError,
    AuthCredentialsError,
    AuthService,
    AuthValidationError,
    UserNotFoundError,
)
from app.core.database import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a new user account and issue a JWT (FR-1)."""
    try:
        result = AuthService.register(
            db=db,
            name=payload.name,
            email=payload.email,
            password=payload.password,
        )
    except AuthConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return AuthResponse(
        user=UserOut.model_validate(result.user),
        token=result.token,
    )


@router.post("/login", response_model=AuthResponse, status_code=status.HTTP_200_OK)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate with email and password and issue a JWT (FR-2)."""
    try:
        result = AuthService.login(
            db=db,
            email=payload.email,
            password=payload.password,
        )
    except AuthCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return AuthResponse(
        user=UserOut.model_validate(result.user),
        token=result.token,
    )


@router.get("/me", response_model=UserOut, status_code=status.HTTP_200_OK)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's profile (FR-3)."""
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut, status_code=status.HTTP_200_OK)
def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update the authenticated user's profile name (FR-3)."""
    try:
        updated = AuthService.update_profile(
            db=db,
            user_id=current_user.id,
            name=payload.name,
        )
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return UserOut.model_validate(updated)


@router.put("/password", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Change the authenticated user's password after verifying the current one (FR-3)."""
    try:
        AuthService.change_password(
            db=db,
            user_id=current_user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except AuthValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return MessageResponse(message="Password updated successfully")


@router.post("/logout", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def logout(
    response: Response,
    auth_ctx: AuthenticatedContext = Depends(get_auth_context),
) -> MessageResponse:
    """Revoke the current JWT and terminate the active session (FR-2)."""
    AuthService.logout(auth_ctx.token)
    if "X-Access-Token" in response.headers:
        del response.headers["X-Access-Token"]
    return MessageResponse(message="Logged out successfully")
