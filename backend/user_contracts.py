"""Shared API contracts for user preferences and article feedback."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


SensitivityCategory = Literal[
    "war_security",
    "sexual_harm_violence",
    "body_image",
]

FeedbackRating = Literal[
    "too_sensitive",
    "just_right",
    "too_filtered",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


class Preferences(StrictModel):

    war_security: int = Field(ge=0, le=10)
    sexual_harm_violence: int = Field(ge=0, le=10)
    body_image: int = Field(ge=0, le=10)


class PreferencesSnapshot(StrictModel):

    preferences: Preferences
    preferences_version: int = Field(ge=0)
    auto_learning_enabled: bool
    reading_history_enabled: bool


class PreferencesUpdate(StrictModel):

    preferences: Preferences
    expected_version: int = Field(ge=0)


class ConsentUpdate(StrictModel):

    auto_learning_enabled: bool
    reading_history_enabled: bool
    expected_version: int = Field(ge=0)


class FeedbackRequest(StrictModel):

    article_id: str
    category: SensitivityCategory | None
    rating: FeedbackRating

    @field_validator("article_id")
    @classmethod
    def validate_article_id(cls, value: str) -> str:

        try:
            return str(UUID(value))

        except ValueError:
            raise ValueError(
                "Invalid article ID"
            ) from None

    @model_validator(mode="after")
    def validate_category(self):

        if self.rating == "just_right":

            if self.category is not None:
                raise ValueError(
                    "just_right requires category=null"
                )

        elif self.category is None:

            raise ValueError(
                "A sensitivity category is required"
            )

        return self


class FeedbackResponse(PreferencesSnapshot):

    preferences_changed: bool
    duplicate: bool

    @model_validator(mode="after")
    def validate_result(self):

        if self.duplicate and self.preferences_changed:

            raise ValueError(
                "Duplicate feedback must not update preferences"
            )

        return self