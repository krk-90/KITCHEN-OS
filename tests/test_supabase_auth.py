import os
import unittest
from unittest.mock import MagicMock, patch

from security.auth import outh


class SupabaseAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = patch.dict(
            os.environ,
            {
                "supabase_url": "https://example.supabase.co",
                "supabase_public_anon_key": "public-test-key",
                "supabase_service_role_key": "service-test-key",
            },
        )
        self.settings.start()
        self.addCleanup(self.settings.stop)

    @patch("security.auth.outh.create_client")
    def test_sign_in_uses_public_client(self, create_client: MagicMock) -> None:
        client = create_client.return_value
        response = client.auth.sign_in_with_password.return_value

        result = outh.sign_in("user@example.com", "password")

        create_client.assert_called_once_with(
            "https://example.supabase.co", "public-test-key"
        )
        client.auth.sign_in_with_password.assert_called_once_with(
            {"email": "user@example.com", "password": "password"}
        )
        self.assertIs(result, response)

    @patch("security.auth.outh.create_client")
    def test_sign_up_uses_public_client(self, create_client: MagicMock) -> None:
        client = create_client.return_value
        response = client.auth.sign_up.return_value

        result = outh.sign_up("user@example.com", "password")

        create_client.assert_called_once_with(
            "https://example.supabase.co", "public-test-key"
        )
        client.auth.sign_up.assert_called_once_with(
            {"email": "user@example.com", "password": "password"}
        )
        self.assertIs(result, response)

    @patch("security.auth.outh.create_client")
    def test_sign_out_sets_session_before_signing_out(
        self, create_client: MagicMock
    ) -> None:
        client = create_client.return_value

        outh.sign_out("access-token", "refresh-token")

        client.auth.set_session.assert_called_once_with(
            "access-token", "refresh-token"
        )
        client.auth.sign_out.assert_called_once_with({"scope": "local"})

    @patch("security.auth.outh.create_client")
    def test_refresh_and_user_validation_use_supabase_auth(
        self, create_client: MagicMock
    ) -> None:
        client = create_client.return_value
        refresh_response = client.auth.refresh_session.return_value
        user_response = client.auth.get_user.return_value

        self.assertIs(outh.refresh_session("refresh-token"), refresh_response)
        self.assertIs(
            outh.get_authenticated_user("access-token"), user_response
        )

        self.assertEqual(create_client.call_count, 2)
        client.auth.refresh_session.assert_called_once_with("refresh-token")
        client.auth.get_user.assert_called_once_with(jwt="access-token")

    @patch("security.auth.outh.create_client")
    def test_admin_client_uses_service_role_key(
        self, create_client: MagicMock
    ) -> None:
        outh.create_admin_client()

        create_client.assert_called_once_with(
            "https://example.supabase.co", "service-test-key"
        )

    @patch("security.auth.outh.create_client")
    def test_missing_setting_fails_before_client_creation(
        self, create_client: MagicMock
    ) -> None:
        with patch.dict(
            os.environ, {"supabase_public_anon_key": ""}
        ), self.assertRaisesRegex(
            RuntimeError, "supabase_public_anon_key"
        ):
            outh.create_auth_client()

        create_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
