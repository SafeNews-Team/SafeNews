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

    # --- Input validation (always, even when learning is disabled) ---

    if not isinstance(preferences, dict):
        raise ValueError("preferences must be a dict")

    if set(preferences.keys()) != set(CATEGORIES):
        raise ValueError(
            "preferences must contain exactly the three categories"
        )

    for key, value in preferences.items():
        # type() check rejects bool, which is a subclass of int.
        if type(value) is not int or not 0 <= value <= 10:
            raise ValueError(f"invalid value for {key}: {value!r}")

    if rating not in RATINGS:
        raise ValueError(f"invalid rating: {rating!r}")

    if category is None:
        if rating != "just_right":
            raise ValueError("category is required for this rating")
    elif category not in CATEGORIES:
        raise ValueError(f"invalid category: {category!r}")

    if type(auto_learning_enabled) is not bool:
        raise ValueError("auto_learning_enabled must be a boolean")

    # --- Learning ---

    result = dict(preferences)

    if auto_learning_enabled and rating == "too_sensitive":
        result[category] = min(result[category] + 1, 10)

    return result