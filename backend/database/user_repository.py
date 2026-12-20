"""Server only. User IDs passed here are VERIFIED Supabase Auth UUIDs, not profile IDs.
Bind the service in backend.user_routes after authentication. Never expose the secret client.
"""
from datetime import datetime, timezone
from typing import Callable, Mapping
from uuid import UUID

from .database import get_db

CATEGORIES = ('war_security', 'sexual_harm_violence', 'body_image')


def verified_auth_id(access_token: str, db=None) -> str:
    """Validate token with Supabase Auth; do not accept an ID supplied by the caller."""
    if not access_token:
        raise ValueError('Missing access token')
    result = (db or get_db()).auth.get_user(access_token)
    if not result.user:
        raise ValueError('Invalid access token')
    return str(UUID(str(result.user.id)))


def _rpc(db, name, **params):
    return db.rpc(name, params).execute().data


def _checked(result):
    # Import lazily so DB-only scripts work before the integration branch merges.
    if isinstance(result, dict) and result.get('error'):
        from backend.user_routes import VersionConflict, UserDataNotFound, UserServiceUnavailable
        error = result['error']
        if error == 'version_conflict':
            raise VersionConflict()
        if error == 'not_found':
            raise UserDataNotFound()
        raise UserServiceUnavailable(error)
    return result


def _profile(db, auth_id):
    rows = db.table('users').select('*').eq('auth_user_id', str(UUID(str(auth_id)))).limit(1).execute().data
    if not rows:
        from backend.user_routes import UserDataNotFound
        raise UserDataNotFound()
    return rows[0]


def _snapshot(row):
    return {'preferences': {key: row[key] for key in CATEGORIES},
            'preferences_version': row['preferences_version'],
            'auto_learning_enabled': row['auto_learning_enabled'],
            'reading_history_enabled': row['reading_history_enabled']}


class SupabaseUserService:
    """Implements UserService protocol. Construct with Hani's pure learning callback.
    Callback signature (snapshot, request) -> dict with all three new preferences.
    Callback must not write DB or perform side effects, since version conflicts can retry.
    """
    def __init__(self, db=None, learner: Callable | None = None):
        self.db = db if db is not None else get_db()
        self.learner = learner

    def create_user_profile(self, user_id: str, display_name: str) -> dict:
        return _rpc(self.db, 'sn_create_profile', p_auth_id=user_id, p_display_name=display_name)

    def get_user_profile(self, user_id: str) -> dict:
        return _profile(self.db, user_id)

    def get_preferences(self, user_id: str):
        from backend.user_contracts import PreferencesSnapshot
        return PreferencesSnapshot.model_validate(_snapshot(self.get_user_profile(user_id)))

    def update_preferences(self, user_id: str, request):
        from backend.user_contracts import PreferencesSnapshot
        data = _checked(_rpc(self.db, 'sn_update_preferences', p_auth_id=user_id,
                             p_expected_version=request.expected_version, p_preferences=request.preferences.model_dump()))
        return PreferencesSnapshot.model_validate(data)

    def update_consents(self, user_id: str, request):
        from backend.user_contracts import PreferencesSnapshot
        data = _checked(_rpc(self.db, 'sn_update_preferences', p_auth_id=user_id,
                             p_expected_version=request.expected_version,
                             p_consents={'auto_learning_enabled': request.auto_learning_enabled,
                                         'reading_history_enabled': request.reading_history_enabled}))
        return PreferencesSnapshot.model_validate(data)

    def update_last_login(self, user_id: str) -> None:
        # Invoke on confirmed login, not on every request. Auth is the identity source.
        self.get_user_profile(user_id)
        self.db.table('users').update({'last_login_at': datetime.now(timezone.utc).isoformat()}).eq('auth_user_id', user_id).execute()

    def submit_feedback(self, user_id: str, request):
        from backend.user_contracts import FeedbackResponse, Preferences
        from backend.user_routes import VersionConflict, UserServiceUnavailable
        for _ in range(3):
            row = self.get_user_profile(user_id)
            snapshot = _snapshot(row)
            # Do not call the learner for a known duplicate. SQL independently checks again under lock.
            existing = self.db.table('article_feedback').select('id').eq('user_id', row['id']).eq('article_id', request.article_id).limit(1).execute().data
            new_prefs = None
            if not existing and snapshot['auto_learning_enabled'] and request.rating != 'just_right':
                if self.learner is None:
                    raise UserServiceUnavailable('Learning callback not connected')
                new_prefs = Preferences.model_validate(self.learner(snapshot, request)).model_dump()
            try:
                data = _checked(_rpc(self.db, 'sn_submit_feedback', p_auth_id=user_id,
                    p_article_id=request.article_id, p_category=request.category, p_rating=request.rating,
                    p_expected_version=snapshot['preferences_version'], p_new_preferences=new_prefs))
                return FeedbackResponse.model_validate(data)
            except VersionConflict:
                continue
        raise VersionConflict()

    def get_feedback(self, user_id: str, limit: int = 100, offset: int = 0) -> list[dict]:
        uid = self.get_user_profile(user_id)['id']
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError('Invalid pagination')
        return self.db.table('article_feedback').select('*').eq('user_id', uid).order('created_at', desc=True).range(offset, offset + limit - 1).execute().data

    def save_reading_event(self, user_id: str, article_id: str) -> bool:
        return _rpc(self.db, 'sn_record_open', p_auth_id=user_id, p_article_id=article_id)

    def get_reading_history(self, user_id: str, limit: int = 100, offset: int = 0) -> list[dict]:
        uid = self.get_user_profile(user_id)['id']
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError('Invalid pagination')
        return self.db.table('reading_history').select('*').eq('user_id', uid).order('opened_at', desc=True).range(offset, offset + limit - 1).execute().data

    def delete_reading_history(self, user_id: str) -> int:
        return _rpc(self.db, 'sn_delete_history', p_auth_id=user_id)
