import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class AuthEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.user = SimpleNamespace(id="user-id", email="user@example.com")
        self.session = SimpleNamespace(
            access_token="access-token",
            refresh_token="refresh-token",
            token_type="bearer",
            expires_in=3600,
            expires_at=1_900_000_000,
        )
        self.auth_response = SimpleNamespace(
            user=self.user, session=self.session
        )

    @patch("app.backend.endpoints.sign_up")
    def test_signup_returns_user_and_session(
        self, sign_up: unittest.mock.MagicMock
    ) -> None:
        sign_up.return_value = self.auth_response

        response = self.client.post(
            "/api/v1/auth/signup",
            json={"email": "user@example.com", "password": "password"},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["id"], "user-id")
        self.assertEqual(
            response.json()["session"]["access_token"], "access-token"
        )
        sign_up.assert_called_once_with("user@example.com", "password")

    @patch("app.backend.endpoints.sign_in")
    def test_signin_returns_tokens(
        self, sign_in: unittest.mock.MagicMock
    ) -> None:
        sign_in.return_value = self.auth_response

        response = self.client.post(
            "/api/v1/auth/signin",
            json={"email": "user@example.com", "password": "password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["session"]["refresh_token"], "refresh-token"
        )

    @patch("app.backend.endpoints.refresh_session")
    def test_refresh_returns_new_session(
        self, refresh_session: unittest.mock.MagicMock
    ) -> None:
        refresh_session.return_value = self.auth_response

        response = self.client.post(
            "/api/v1/auth/refresh", json={"refresh_token": "old-refresh"}
        )

        self.assertEqual(response.status_code, 200)
        refresh_session.assert_called_once_with("old-refresh")

    @patch("app.backend.endpoints.sign_out")
    def test_signout_requires_bearer_and_revokes_session(
        self, sign_out: unittest.mock.MagicMock
    ) -> None:
        response = self.client.post(
            "/api/v1/auth/signout",
            headers={"Authorization": "Bearer access-token"},
            json={"refresh_token": "refresh-token"},
        )

        self.assertEqual(response.status_code, 200)
        sign_out.assert_called_once_with("access-token", "refresh-token")

    @patch("app.backend.endpoints.get_authenticated_user")
    def test_me_validates_bearer_token(
        self, get_authenticated_user: unittest.mock.MagicMock
    ) -> None:
        get_authenticated_user.return_value = SimpleNamespace(user=self.user)

        response = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer access-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "id": "user-id",
            "email": "user@example.com",
        })
        get_authenticated_user.assert_called_once_with("access-token")

    def test_me_rejects_missing_bearer_token(self) -> None:
        response = self.client.get("/api/v1/auth/me")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")


if __name__ == "__main__":
    unittest.main()
