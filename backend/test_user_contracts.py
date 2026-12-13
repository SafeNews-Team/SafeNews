import unittest

from pydantic import ValidationError

from .user_contracts import (
    ConsentUpdate,
    FeedbackRequest,
    FeedbackResponse,
    Preferences,
    PreferencesSnapshot,
    PreferencesUpdate,
)


PREFS = {
    "war_security": 5,
    "sexual_harm_violence": 7,
    "body_image": 3,
}


FEEDBACK = {
    "article_id": "20000000-0000-4000-8000-000000000001",
    "category": "war_security",
    "rating": "too_sensitive",
}


SNAPSHOT = {
    "preferences": PREFS,
    "preferences_version": 0,
    "auto_learning_enabled": False,
    "reading_history_enabled": False,
}


class ContractTests(unittest.TestCase):

    def test_valid_preferences(self):

        self.assertEqual(
            Preferences(**PREFS).model_dump(),
            PREFS
        )

    def test_preference_boundaries(self):

        for score in (0, 10):

            with self.subTest(score=score):

                Preferences(
                    **{**PREFS, "war_security": score}
                )

    def test_invalid_scores(self):

        for score in (-1, 11, True, 5.5, "5"):

            with self.subTest(score=score):

                with self.assertRaises(ValidationError):

                    Preferences(
                        **{**PREFS, "war_security": score}
                    )

    def test_missing_or_extra_categories(self):

        for values in (
            {"war_security": 5},
            {**PREFS, "other": 2}
        ):

            with self.subTest(values=values):

                with self.assertRaises(ValidationError):
                    Preferences(**values)

    def test_preferences_snapshot(self):

        self.assertEqual(
            PreferencesSnapshot(**SNAPSHOT).model_dump(),
            SNAPSHOT
        )

    def test_preference_update(self):

        PreferencesUpdate(
            preferences=PREFS,
            expected_version=0
        )

        for version in (-1, True, "1"):

            with self.subTest(version=version):

                with self.assertRaises(ValidationError):

                    PreferencesUpdate(
                        preferences=PREFS,
                        expected_version=version
                    )

    def test_explicit_consent(self):

        ConsentUpdate(
            auto_learning_enabled=True,
            reading_history_enabled=False,
            expected_version=0
        )

        for value in (1, "true", None):

            with self.subTest(value=value):

                with self.assertRaises(ValidationError):

                    ConsentUpdate(
                        auto_learning_enabled=value,
                        reading_history_enabled=False,
                        expected_version=0
                    )

    def test_valid_feedback(self):

        for rating in ("too_sensitive", "too_filtered"):

            with self.subTest(rating=rating):

                FeedbackRequest(
                    **{**FEEDBACK, "rating": rating}
                )

        FeedbackRequest(
            **{
                **FEEDBACK,
                "rating": "just_right",
                "category": None
            }
        )

    def test_category_rules(self):

        for rating, category in (
            ("too_sensitive", None),
            ("too_filtered", None),
            ("just_right", "war_security")
        ):

            with self.subTest(
                rating=rating,
                category=category
            ):

                with self.assertRaises(ValidationError):

                    FeedbackRequest(
                        **{
                            **FEEDBACK,
                            "rating": rating,
                            "category": category
                        }
                    )

    def test_invalid_feedback_fields(self):

        for updates in (
            {"rating": "unknown"},
            {"category": "neutral"},
            {"article_id": "demo-123"}
        ):

            with self.subTest(updates=updates):

                with self.assertRaises(ValidationError):

                    FeedbackRequest(
                        **{**FEEDBACK, **updates}
                    )

    def test_reject_client_identity_and_learning_flag(self):

        for updates in (
            {"user_id": "other-user"},
            {"auto_learning_enabled": True},
            {"preferences": PREFS}
        ):

            with self.subTest(updates=updates):

                with self.assertRaises(ValidationError):

                    FeedbackRequest(
                        **{**FEEDBACK, **updates}
                    )

    def test_feedback_response(self):

        FeedbackResponse(
            **SNAPSHOT,
            preferences_changed=False,
            duplicate=True
        )

        FeedbackResponse(
            **SNAPSHOT,
            preferences_changed=False,
            duplicate=False
        )

        with self.assertRaises(ValidationError):

            FeedbackResponse(
                **SNAPSHOT,
                preferences_changed=True,
                duplicate=True
            )


if __name__ == "__main__":
    unittest.main()