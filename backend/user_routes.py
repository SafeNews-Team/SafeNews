"""User API routes. Persistence is injected, not implemented here."""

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
        self, user_id: str
    ) -> PreferencesSnapshot: ...

    def update_preferences(
        self, user_id: str, request: PreferencesUpdate
    ) -> PreferencesSnapshot: ...

    def update_consents(
        self, user_id: str, request: ConsentUpdate
    ) -> PreferencesSnapshot: ...

    def submit_feedback(
        self, user_id: str, request: FeedbackRequest
    ) -> FeedbackResponse: ...


class VersionConflict(Exception):
    pass


class UserDataNotFound(Exception):
    pass


class UserServiceUnavailable(Exception):
    pass


def get_user_service() -> UserService:

    raise HTTPException(
        503,
        'User storage is not configured'
    )


T = TypeVar('T')


def call_service(operation: Callable[[], T]) -> T:

    try:
        return operation()

    except VersionConflict:
        raise HTTPException(
            409,
            'Preferences have changed; reload and retry'
        ) from None

    except UserDataNotFound:
        raise HTTPException(
            404,
            'Requested data not found'
        ) from None

    except UserServiceUnavailable:
        raise HTTPException(
            503,
            'User service unavailable'
        ) from None


def create_user_router(
    require_user: Callable
) -> APIRouter:

    router = APIRouter(
        prefix='/api',
        tags=['User']
    )

    @router.get(
        '/preferences',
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
        '/preferences',
        response_model=PreferencesSnapshot
    )
    def update_preferences(
        request: PreferencesUpdate,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.update_preferences(
                user_id, request
            )
        )

    @router.put(
        '/consents',
        response_model=PreferencesSnapshot
    )
    def update_consents(
        request: ConsentUpdate,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.update_consents(
                user_id, request
            )
        )

    @router.post(
        '/feedback',
        response_model=FeedbackResponse
    )
    def submit_feedback(
        request: FeedbackRequest,
        user_id: str = Depends(require_user),
        service: UserService = Depends(get_user_service),
    ):

        return call_service(
            lambda: service.submit_feedback(
                user_id, request
            )
        )

    return router