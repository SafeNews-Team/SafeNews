import unittest

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

from .user_contracts import (
    PreferencesSnapshot,
    FeedbackResponse,
)

from .user_routes import (
    create_user_router,
    get_user_service,
    VersionConflict,
    UserDataNotFound,
    UserServiceUnavailable,
)


PREFS = {
    'war_security': 5,
    'sexual_harm_violence': 7,
    'body_image': 3,
}

SNAPSHOT = {
    'preferences': PREFS,
    'preferences_version': 0,
    'auto_learning_enabled': False,
    'reading_history_enabled': False,
}

UPDATE = {
    'preferences': PREFS,
    'expected_version': 0,
}

CONSENTS = {
    'auto_learning_enabled': True,
    'reading_history_enabled': False,
    'expected_version': 0,
}

FEEDBACK = {
    'article_id': '20000000-0000-4000-8000-000000000001',
    'rating': 'too_sensitive',
    'category': 'war_security',
}

HEADERS = {
    'Authorization': 'Bearer test-only'
}


def fake_auth(
    authorization: str | None = Header(default=None)
) -> str:

    if authorization != HEADERS['Authorization']:

        raise HTTPException(
            401,
            'Authentication required'
        )

    return 'test-user'


class FakeService:

    def __init__(self):
        self.calls = []
        self.error = None

    def record(self, name, user_id, request=None):

        self.calls.append(
            (name, user_id, request)
        )

        if self.error:
            raise self.error

    def get_preferences(self, user_id):

        self.record('get', user_id)

        return PreferencesSnapshot(**SNAPSHOT)

    def update_preferences(self, user_id, request):

        self.record(
            'update',
            user_id,
            request.model_dump()
        )

        return PreferencesSnapshot(**SNAPSHOT)

    def update_consents(self, user_id, request):

        self.record(
            'consents',
            user_id,
            request.model_dump()
        )

        return PreferencesSnapshot(**SNAPSHOT)

    def submit_feedback(self, user_id, request):

        self.record(
            'feedback',
            user_id,
            request.model_dump()
        )

        return FeedbackResponse(
            **SNAPSHOT,
            preferences_changed=False,
            duplicate=True
        )


class UserRouteTests(unittest.TestCase):

    def setUp(self):

        self.app = FastAPI()

        self.app.include_router(
            create_user_router(fake_auth)
        )

        self.service = FakeService()

        self.app.dependency_overrides[
            get_user_service
        ] = lambda: self.service

        self.client = TestClient(self.app)

        self.addCleanup(self.client.close)

    def test_auth_required_for_all_routes(self):

        for method, path, body in (
            ('GET', '/api/preferences', None),
            ('PUT', '/api/preferences', UPDATE),
            ('PUT', '/api/consents', CONSENTS),
            ('POST', '/api/feedback', FEEDBACK),
        ):

            with self.subTest(path=path, method=method):

                response = self.client.request(
                    method,
                    path,
                    json=body
                )

                self.assertEqual(
                    response.status_code, 401
                )

        self.assertEqual(self.service.calls, [])

    def test_get_preferences(self):

        response = self.client.get(
            '/api/preferences',
            headers=HEADERS
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), SNAPSHOT)

        self.assertEqual(
            self.service.calls,
            [('get', 'test-user', None)]
        )

    def test_update_preferences(self):

        response = self.client.put(
            '/api/preferences',
            headers=HEADERS,
            json=UPDATE
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            self.service.calls,
            [('update', 'test-user', UPDATE)]
        )

    def test_update_consents(self):

        response = self.client.put(
            '/api/consents',
            headers=HEADERS,
            json=CONSENTS
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            self.service.calls,
            [('consents', 'test-user', CONSENTS)]
        )

    def test_feedback_response(self):

        response = self.client.post(
            '/api/feedback',
            headers=HEADERS,
            json=FEEDBACK
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            response.json()['duplicate']
        )

        self.assertFalse(
            response.json()['preferences_changed']
        )

        self.assertEqual(
            self.service.calls,
            [('feedback', 'test-user', FEEDBACK)]
        )

    def test_reject_forged_identity(self):

        response = self.client.post(
            '/api/feedback',
            headers=HEADERS,
            json={
                **FEEDBACK,
                'user_id': 'another-user'
            }
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(self.service.calls, [])

    def test_service_errors(self):

        for error, status in (
            (VersionConflict('private'), 409),
            (UserDataNotFound('private'), 404),
            (UserServiceUnavailable('private'), 503),
        ):

            with self.subTest(status=status):

                self.service.error = error

                response = self.client.put(
                    '/api/preferences',
                    headers=HEADERS,
                    json=UPDATE
                )

                self.assertEqual(
                    response.status_code, status
                )

                self.assertNotIn(
                    'private', response.text
                )

    def test_unconfigured_storage(self):

        self.app.dependency_overrides.clear()

        response = self.client.get(
            '/api/preferences',
            headers=HEADERS
        )

        self.assertEqual(response.status_code, 503)


if __name__ == '__main__':
    unittest.main()