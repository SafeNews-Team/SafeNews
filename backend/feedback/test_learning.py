import unittest

from .learning import update_preferences_from_feedback


class LearningTests(unittest.TestCase):

    def setUp(self):
        self.preferences = {
            "war_security": 5,
            "sexual_harm_violence": 7,
            "body_image": 3,
        }

    def test_increase_sensitivity(self):

        result = update_preferences_from_feedback(
            self.preferences,
            "war_security",
            "too_sensitive",
            True
        )

        self.assertEqual(result, {
            "war_security": 6,
            "sexual_harm_violence": 7,
            "body_image": 3,
        })

    def test_learning_disabled(self):

        result = update_preferences_from_feedback(
            self.preferences,
            "war_security",
            "too_sensitive",
            False
        )

        self.assertEqual(result, self.preferences)

    def test_original_preferences_unchanged(self):

        original = self.preferences.copy()

        result = update_preferences_from_feedback(
            self.preferences,
            "war_security",
            "too_sensitive",
            True
        )

        self.assertEqual(self.preferences, original)
        self.assertIsNot(result, self.preferences)

    def test_maximum_sensitivity_stays_10(self):

        self.preferences["war_security"] = 10

        result = update_preferences_from_feedback(
            self.preferences,
            "war_security",
            "too_sensitive",
            True
        )

        self.assertEqual(result["war_security"], 10)

    def test_minimum_sensitivity_increases(self):

        self.preferences["body_image"] = 0

        result = update_preferences_from_feedback(
            self.preferences,
            "body_image",
            "too_sensitive",
            True
        )

        self.assertEqual(result["body_image"], 1)
        self.assertEqual(result["war_security"], 5)
        self.assertEqual(result["sexual_harm_violence"], 7)

    def test_just_right_with_category(self):

        result = update_preferences_from_feedback(
            self.preferences,
            "war_security",
            "just_right",
            True
        )

        self.assertEqual(result, self.preferences)
        self.assertIsNot(result, self.preferences)

    def test_just_right_without_category(self):

        result = update_preferences_from_feedback(
            self.preferences,
            None,
            "just_right",
            True
        )

        self.assertEqual(result, self.preferences)
        self.assertIsNot(result, self.preferences)

    def test_too_filtered_does_not_decrease(self):

        result = update_preferences_from_feedback(
            self.preferences,
            "sexual_harm_violence",
            "too_filtered",
            True
        )

        self.assertEqual(result, self.preferences)
        self.assertIsNot(result, self.preferences)

    def test_invalid_category(self):

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                self.preferences,
                "sports",
                "too_sensitive",
                True
            )

    def test_none_category_requires_just_right(self):

        for rating in ("too_sensitive", "too_filtered"):
            with self.subTest(rating=rating):
                with self.assertRaises(ValueError):
                    update_preferences_from_feedback(
                        self.preferences,
                        None,
                        rating,
                        True
                    )

    def test_invalid_rating(self):

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                self.preferences,
                "war_security",
                "bad",
                True
            )

    def test_invalid_preference_values(self):

        for bad_value in (-1, 11, 5.0, "5", None, True, False):
            with self.subTest(value=bad_value):
                preferences = dict(self.preferences)
                preferences["war_security"] = bad_value

                with self.assertRaises(ValueError):
                    update_preferences_from_feedback(
                        preferences,
                        "war_security",
                        "too_sensitive",
                        True
                    )

    def test_preferences_not_a_dict(self):

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                [5, 7, 3],
                "war_security",
                "too_sensitive",
                True
            )

    def test_missing_preference_category(self):

        del self.preferences["body_image"]

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                self.preferences,
                "war_security",
                "too_sensitive",
                True
            )

    def test_extra_preference_category(self):

        self.preferences["sports"] = 4

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                self.preferences,
                "war_security",
                "too_sensitive",
                True
            )

    def test_invalid_auto_learning_enabled(self):

        for bad_value in (1, 0, "yes", None):
            with self.subTest(value=bad_value):
                with self.assertRaises(ValueError):
                    update_preferences_from_feedback(
                        self.preferences,
                        "war_security",
                        "too_sensitive",
                        bad_value
                    )

    def test_validation_runs_when_learning_disabled(self):

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                self.preferences,
                "sports",
                "too_sensitive",
                False
            )

        self.preferences["war_security"] = 11

        with self.assertRaises(ValueError):
            update_preferences_from_feedback(
                self.preferences,
                "war_security",
                "just_right",
                False
            )


if __name__ == "__main__":
    unittest.main()