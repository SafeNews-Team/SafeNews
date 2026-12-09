"""Pure decision engine. Uses the v2 team category and preference contract."""

CATEGORY_MAPPING = {
    "war_security": "war_security",
    "sexual_harm_violence": "sexual_harm_violence",
    "body_image": "body_image",
}


def validate_preferences(preferences: dict) -> None:
    if not isinstance(preferences, dict):
        raise ValueError("Expected preferences dictionary")

    for key in CATEGORY_MAPPING.values():
        level = preferences.get(key)

        if type(level) is not int or not 0 <= level <= 10:
            raise ValueError(f"Invalid preference: {key}")


def validate_inputs(sentence: dict, preferences: dict) -> None:
    validate_preferences(preferences)

    if not isinstance(sentence, dict):
        raise ValueError("Expected sentence dictionary")

    category = sentence.get("category")

    if not isinstance(category, str) or (
        category != "neutral" and category not in CATEGORY_MAPPING
    ):
        raise ValueError("Invalid category")

    sentence_id = sentence.get("sentence_id")

    if not isinstance(sentence_id, str) or not sentence_id.strip():
        raise ValueError("Invalid sentence_id")

    score = sentence.get("sensitivity_score")

    if type(score) is not int or not 0 <= score <= 10:
        raise ValueError("Invalid sensitivity_score")

    for field in ("essential", "public_safety"):
        if type(sentence.get(field)) is not bool:
            raise ValueError(f"Invalid {field}")

    facts = sentence.get("essential_facts")

    if not isinstance(facts, list) or any(
        not isinstance(fact, str) or not fact.strip()
        for fact in facts
    ):
        raise ValueError("Invalid essential_facts")


def decide_action(sentence: dict, preferences: dict) -> str:
    validate_inputs(sentence, preferences)

    category = sentence["category"]
    sentence_id = sentence["sentence_id"]
    score = sentence["sensitivity_score"]
    essential = sentence["essential"]
    public_safety = sentence["public_safety"]
    essential_facts = sentence["essential_facts"]

    if public_safety or category == "neutral":
        return "keep"

    user_score = preferences[CATEGORY_MAPPING[category]]

    if user_score + score <= 10:
        return "keep"

    if essential or essential_facts or sentence_id == "headline":
        return "rewrite"

    return "hide"