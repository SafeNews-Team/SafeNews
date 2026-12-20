"""Connect authenticated users, database storage and feedback learning."""

from fastapi import HTTPException

from .api_clients import get_read_client

from .database.user_repository import (
    SupabaseUserService,
)

from .feedback.learning import (
    update_preferences_from_feedback,
)

from .user_routes import UserDataNotFound


def learn(snapshot, request):
    """Calculate updated preferences from user feedback."""

    return update_preferences_from_feedback(
        snapshot["preferences"],
        request.category,
        request.rating,
        snapshot["auto_learning_enabled"],
    )


class AccountService(SupabaseUserService):
    """Manage authenticated user profiles and preferences."""

    def get_preferences(self, user_id: str):

        try:

            return super().get_preferences(user_id)

        except UserDataNotFound:

            # Create a profile for an existing Auth account
            # that does not have a database profile yet.

            self.create_user_profile(
                user_id,
                "SafeNews",
            )

            return super().get_preferences(user_id)


def configured_service():
    """Provide the database service to FastAPI."""

    try:

        return AccountService(
            db=get_read_client(),
            learner=learn,
        )

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Account storage unavailable",
        ) from None