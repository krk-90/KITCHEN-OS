"""HTTP endpoints for Supabase Auth."""

from typing import Any, NoReturn

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from supabase_auth.errors import AuthApiError

from security.auth.outh import (
    get_authenticated_user,
    refresh_session,
    sign_in,
    sign_out,
    sign_up,
)

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer_scheme = HTTPBearer(auto_error=False)
_bearer_dependency = Depends(_bearer_scheme)


class CredentialsRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=8192)


class SignOutRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=8192)


class UserResponse(BaseModel):
    id: str
    email: str | None = None


class SessionResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    expires_at: int | None = None


class AuthResponse(BaseModel):
    user: UserResponse | None = None
    session: SessionResponse | None = None


class MessageResponse(BaseModel):
    message: str


def _raise_auth_error(error: AuthApiError) -> NoReturn:
    if 400 <= error.status < 500:
        raise HTTPException(
            status_code=error.status,
            detail=error.message,
            headers=(
                {"WWW-Authenticate": "Bearer"}
                if error.status == status.HTTP_401_UNAUTHORIZED
                else None
            ),
        ) from error
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Supabase Auth is temporarily unavailable.",
    ) from error


def _get_access_token(
    credentials: HTTPAuthorizationCredentials | None = _bearer_dependency,
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


def _to_auth_response(response: Any) -> AuthResponse:
    user = response.user
    session = response.session
    return AuthResponse(
        user=UserResponse(id=user.id, email=user.email) if user else None,
        session=(
            SessionResponse(
                access_token=session.access_token,
                refresh_token=session.refresh_token,
                token_type=session.token_type,
                expires_in=session.expires_in,
                expires_at=session.expires_at,
            )
            if session
            else None
        ),
    )


@router.post(
    "/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(request: CredentialsRequest) -> AuthResponse:
    try:
        return _to_auth_response(sign_up(request.email, request.password))
    except AuthApiError as error:
        _raise_auth_error(error)


@router.post("/signin", response_model=AuthResponse)
def signin(request: CredentialsRequest) -> AuthResponse:
    try:
        return _to_auth_response(sign_in(request.email, request.password))
    except AuthApiError as error:
        _raise_auth_error(error)


@router.post("/refresh", response_model=AuthResponse)
def refresh(request: RefreshRequest) -> AuthResponse:
    try:
        return _to_auth_response(refresh_session(request.refresh_token))
    except AuthApiError as error:
        _raise_auth_error(error)


@router.post("/signout", response_model=MessageResponse)
def signout(
    request: SignOutRequest,
    access_token: str = Depends(_get_access_token),
) -> MessageResponse:
    try:
        sign_out(access_token, request.refresh_token)
    except AuthApiError as error:
        _raise_auth_error(error)
    return MessageResponse(message="Signed out.")


@router.get("/me", response_model=UserResponse)
def current_user(
    access_token: str = Depends(_get_access_token),
) -> UserResponse:
    try:
        response = get_authenticated_user(access_token)
    except AuthApiError as error:
        _raise_auth_error(error)
    if response is None or response.user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return UserResponse(id=response.user.id, email=response.user.email)
