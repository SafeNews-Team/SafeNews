import unittest

from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from .auth import require_user


class FakeAuthError(Exception):

    def __init__(self, status):
        self.status = status


class AuthTests(unittest.TestCase):

    def setUp(self):

        patcher = patch("backend.auth.get_db")

        self.db = patcher.start()

        self.addCleanup(patcher.stop)

        self.auth = self.db.return_value.auth

    def credentials(self, token="header.payload.signature"):

        return HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=token
        )

    def test_missing_token(self):

        with self.assertRaises(HTTPException) as ctx:
            require_user(None)

        self.assertEqual(ctx.exception.status_code, 401)
        self.db.assert_not_called()

    def test_invalid_token_format(self):

        with self.assertRaises(HTTPException) as ctx:
            require_user(self.credentials("invalid"))

        self.assertEqual(ctx.exception.status_code, 401)
        self.db.assert_not_called()

    def test_valid_user(self):

        self.auth.get_user.return_value = SimpleNamespace(
            user=SimpleNamespace(id="test-user-id")
        )

        result = require_user(self.credentials())

        self.assertEqual(result, "test-user-id")

        self.auth.get_user.assert_called_once_with(
            "header.payload.signature"
        )

    def test_expired_token(self):

        self.auth.get_user.side_effect = FakeAuthError(401)

        with self.assertRaises(HTTPException) as ctx:
            require_user(self.credentials())

        self.assertEqual(ctx.exception.status_code, 401)

    def test_missing_user(self):

        self.auth.get_user.return_value = SimpleNamespace(
            user=None
        )

        with self.assertRaises(HTTPException) as ctx:
            require_user(self.credentials())

        self.assertEqual(ctx.exception.status_code, 401)

    def test_auth_service_unavailable(self):

        self.auth.get_user.side_effect = RuntimeError(
            "Private server details"
        )

        with self.assertRaises(HTTPException) as ctx:
            require_user(self.credentials())

        self.assertEqual(ctx.exception.status_code, 503)

        self.assertNotIn(
            "Private server details",
            str(ctx.exception.detail)
        )


if __name__ == "__main__":
    unittest.main()