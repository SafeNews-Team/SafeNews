"""Trusted server persistence. Version arguments are trusted application constants."""
from .database import get_db
from .user_repository import _rpc, _checked


class ArticleRepository:
    def __init__(self, db=None):
        self.db = db if db is not None else get_db()

    def get_processable_articles(self, analysis_version: str, limit: int = 100, offset: int = 0) -> list[dict]:
        if not 1 <= limit <= 100 or offset < 0 or not analysis_version or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in analysis_version):
            raise ValueError('Invalid pagination or analysis version')
        return (self.db.table('articles').select('*').eq('processing_allowed', True)
                .or_(f'analysis.is.null,analysis_version.is.null,analysis_version.neq.{analysis_version}')
                .order('id').range(offset, offset + limit - 1).execute().data)

    def save_article_rewrite(self, row: dict) -> list[dict]:
        return self.db.table('article_rewrites').upsert(row, on_conflict='article_id,sentence_id,content_hash,analysis_version,rewrite_version').execute().data

    def get_valid_rewrites(self, article_id: str, content_hash: str, analysis_version: str, rewrite_version: str) -> dict:
        rows = _rpc(self.db, 'sn_valid_rewrites', p_article_id=article_id, p_hash=content_hash,
                    p_analysis=analysis_version, p_rewrite=rewrite_version)
        return {row['sentence_id']: row for row in rows}

    def save_personalized_article(self, user_id: str, row: dict) -> dict:
        # user_id is verified Auth ID, row contains the generation-time version snapshot.
        return _checked(_rpc(self.db, 'sn_save_feed', p_auth_id=user_id, p_row=row))

    def get_verified_feed(self, user_id: str, analysis_version: str, rewrite_version: str, algorithm_version: str) -> list[dict]:
        return _rpc(self.db, 'sn_verified_feed', p_auth_id=user_id, p_analysis=analysis_version,
                    p_rewrite=rewrite_version, p_algorithm=algorithm_version)

    def acquire_worker_lock(self, lock_name: str, owner_id: str, ttl_seconds: int) -> bool:
        return _rpc(self.db, 'sn_acquire_worker_lock', p_lock_name=lock_name, p_owner_id=owner_id, p_ttl_seconds=ttl_seconds)

    def release_worker_lock(self, lock_name: str, owner_id: str) -> bool:
        return _rpc(self.db, 'sn_release_worker_lock', p_lock_name=lock_name, p_owner_id=owner_id)
