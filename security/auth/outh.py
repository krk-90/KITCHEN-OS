import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase import Client, create_client

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env")


def _required_setting(name: str) -> str:
    value = os.getenv(name)
    if not value or not value.strip():
        raise RuntimeError(f"Missing required Supabase setting: {name}")
    return value.strip()


def create_auth_client() -> Client:
    """Create an anon-key client for user authentication operations."""
    return create_client(
        _required_setting("supabase_url"),
        _required_setting("supabase_public_anon_key"),
    )


def create_admin_client() -> Client:
    """Create a privileged client for trusted server-side admin operations only."""
    return create_client(
        _required_setting("supabase_url"),
        _required_setting("supabase_service_role_key"),
    )


def sign_up(email: str, password: str) -> Any:
    """Register a user with Supabase Auth."""
    return create_auth_client().auth.sign_up(
        {"email": email, "password": password}
    )


def sign_in(email: str, password: str) -> Any:
    """Sign in with email and password."""
    return create_auth_client().auth.sign_in_with_password(
        {"email": email, "password": password}
    )


def sign_out(access_token: str, refresh_token: str) -> Any:
    """Sign out this session without signing out the user's other sessions."""
    client = create_auth_client()
    client.auth.set_session(access_token, refresh_token)
    return client.auth.sign_out({"scope": "local"})


def refresh_session(refresh_token: str) -> Any:
    """Refresh a session using its refresh token."""
    return create_auth_client().auth.refresh_session(refresh_token)


def get_authenticated_user(access_token: str) -> Any:
    """Validate an access token with Supabase and return the user response."""
    return create_auth_client().auth.get_user(jwt=access_token)