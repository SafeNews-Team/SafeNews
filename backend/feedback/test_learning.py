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

    # TODO: Add tests for:
    # - Maximum sensitivity (10)
    # - Minimum sensitivity (0)
    # - just_right feedback
    # - too_filtered feedback
    # - Invalid category
    # - Invalid rating
    # - Invalid preference values
    # - Missing preference categories
    # - Invalid auto_learning_enabled value


if __name__ == "__main__":
    unittest.main()