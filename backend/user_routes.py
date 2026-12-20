"""SafeNews authenticated user API routes."""

from uuid import UUID
from typing import Callable, Protocol, TypeVar

from fastapi import APIRouter, Depends, HTTPException

from .user_contracts import (
    PreferencesSnapshot,
    PreferencesUpdate,
    ConsentUpdate,
    FeedbackRequest,
    FeedbackResponse,
)


class UserService(Protocol):

    def get_preferences(
        self,
        user_id: str
    ) -> PreferencesSnapshot: ...

    def update_preferences(
        self,
        user_id: str,
        request: PreferencesUpdate
    ) -> PreferencesSnapshot: ...

    def update_consents(
        self,
        user_id: str,
        request: ConsentUpdate
    ) -> PreferencesSnapshot: ...

    def submit_feedback(
        self,
        user_id: str,
        request: FeedbackRequest
    ) -> FeedbackResponse: ...

    def save_reading_event(
        self,
        user_id: str,
        article_id: str
    ) -> bool: ...


class VersionConflict(Exception):
    pass


class UserDataNotFound(Exception):
    pass


class UserServiceUnavailable(Exception):
    pass


def get_user_service() -> UserService:

    raise HTTPException(
        status_code=503,
        detail="User storage is not configured"
    )


T = TypeVar("T")


def call_service(operation: Callable[[], T]) -> T:

    try:

        return operation()

    except VersionConflict:

        raise HTTPException(
            status_code=409,
            detail="Preferences have changed; reload and retry"
        ) from None

    except UserDataNotFound:

        raise HTTPException(
            status_code=404,
            detail="Requested data not found"
        ) from None

    except UserServiceUnavailable:

        raise HTTPException(
            status_code=503,
            detail="User service unavailable"
        ) from None


def create_user_router(
    require_user: Callable
) -> APIRouter:

    router = APIRouter(
        prefix="/api",
        tags=["User"]
    )

    @router.get(
        "/preferences",
        response_model=PreferencesSnapshot
    )
    def get_preferences(
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.get_preferences(user_id)
        )

    @router.put(
        "/preferences",
        response_model=PreferencesSnapshot
    )
    def update_preferences(
        request: PreferencesUpdate,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.update_preferences(
                user_id,
                request
            )
        )

    @router.put(
        "/consents",
        response_model=PreferencesSnapshot
    )
    def update_consents(
        request: ConsentUpdate,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.update_consents(
                user_id,
                request
            )
        )

    @router.post(
        "/feedback",
        response_model=FeedbackResponse
    )
    def submit_feedback(
        request: FeedbackRequest,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.submit_feedback(
                user_id,
                request
            )
        )

    @router.post(
        "/articles/{article_id}/open"
    )
    def record_open(
        article_id: UUID,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        saved = call_service(
            lambda: service.save_reading_event(
                user_id,
                str(article_id)
            )
        )

        return {
            "saved": saved
        }

    return router