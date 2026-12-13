"""SafeNews - Adaptive User Learning."""

CATEGORIES = (
    "war_security",
    "sexual_harm_violence",
    "body_image",
)

RATINGS = (
    "too_sensitive",
    "just_right",
    "too_filtered",
)


def update_preferences_from_feedback(
    preferences: dict,
    category: str | None,
    rating: str,
    auto_learning_enabled: bool
) -> dict:
    """
    Calculate updated user preferences from explicit feedback.

    Requirements:
    1. Validate all input parameters.
    2. Preferences must contain exactly the three categories.
    3. Each preference must be an integer between 0 and 10.
       Boolean values are not valid scores.
    4. Validate the rating and category.
       Category may be None only for just_right.
    5. auto_learning_enabled must be a boolean.
    6. If automatic learning is disabled, do not change preferences.
    7. too_sensitive: increase the selected preference by 1,
       without exceeding 10.
    8. just_right: do not change preferences.
    9. too_filtered: do not decrease preferences automatically.
    10. Do not modify the original dictionary.
    11. Return a new preferences dictionary.
    12. Raise ValueError for invalid input.

    No database or external API calls are required.
    """

    # TODO: Implement the learning algorithm.

    raise NotImplementedError(
        "Feedback learning is not implemented yet"
    )