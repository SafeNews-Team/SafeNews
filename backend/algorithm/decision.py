CATEGORY_MAPPING = {
    "war": "war_security",
    "violence": "sexual_harm_violence",
    "body_image": "body_image"
}


def validate_inputs(sentence: dict, preferences: dict) -> None:

    if not isinstance(sentence, dict) or not isinstance(preferences, dict):
        raise ValueError("Expected dictionaries")

    category = sentence.get("category")

    if not isinstance(category, str) or (
        category != "neutral" and category not in CATEGORY_MAPPING
    ):
        raise ValueError("Invalid category")

    sentence_id = sentence.get("sentence_id")

    if not isinstance(sentence_id, str) or not sentence_id.strip():
        raise ValueError("Invalid sentence_id")

    score = sentence.get("sensitivity_score")

    if type(score) is not int or not 1 <= score <= 10:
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

    for key in CATEGORY_MAPPING.values():
        level = preferences.get(key)

        if type(level) is not int or not 0 <= level <= 10:
            raise ValueError(f"Invalid preference: {key}")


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

    preference_key = CATEGORY_MAPPING[category]
    user_score = preferences[preference_key]

    if user_score + score <= 10:
        return "keep"

    if essential or essential_facts or sentence_id == "headline":
        return "rewrite"

    return "hide"