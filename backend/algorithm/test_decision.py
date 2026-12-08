from decision import decide_action

preferences = {
    "war_security": 7,
    "sexual_harm_violence": 3,
    "body_image": 5
}

base_sentence = {
    "sentence_id": "s1",
    "category": "war",
    "sensitivity_score": 8,
    "essential": False,
    "public_safety": False,
    "essential_facts": []
}

test_cases = [
    ("Sensitive sentence", {}, "hide"),

    ("Essential sentence",
     {"essential": True}, "rewrite"),

    ("Public safety",
     {"public_safety": True}, "keep"),

    ("Neutral content",
     {"category": "neutral"}, "keep"),

    ("Low sensitivity",
     {"sensitivity_score": 2}, "keep"),

    ("Boundary value",
     {"sensitivity_score": 3}, "keep"),

    ("Above boundary",
     {"sensitivity_score": 4}, "hide"),

    ("Sensitive headline",
     {"sentence_id": "headline"}, "rewrite"),

    ("Essential facts",
     {"essential_facts": ["Important fact"]}, "rewrite"),

    ("Violence category",
     {"category": "violence", "sensitivity_score": 6}, "keep"),

    ("Body image category",
     {"category": "body_image", "sensitivity_score": 6}, "hide")
]

for name, changes, expected in test_cases:
    sentence = {**base_sentence, **changes}

    result = decide_action(sentence, preferences)

    assert result == expected, (
        f"{name}: expected {expected}, got {result}"
    )

    print(f"PASS: {name}")

print(f"\nAll {len(test_cases)} tests passed!")


invalid_cases = [
    (
        "Score too high",
        {**base_sentence, "sensitivity_score": 15},
        preferences
    ),
    (
        "Negative score",
        {**base_sentence, "sensitivity_score": -2},
        preferences
    ),
    (
        "Boolean score",
        {**base_sentence, "sensitivity_score": True},
        preferences
    ),
    (
        "Unknown category",
        {**base_sentence, "category": "unknown"},
        preferences
    ),
    (
        "Invalid essential",
        {**base_sentence, "essential": "False"},
        preferences
    ),
    (
        "Invalid public safety",
        {**base_sentence, "public_safety": 1},
        preferences
    ),
    (
        "Invalid facts",
        {**base_sentence, "essential_facts": "fact"},
        preferences
    ),
    (
        "Missing sentence ID",
        {
            k: v for k, v in base_sentence.items()
            if k != "sentence_id"
        },
        preferences
    ),
    (
        "Invalid user score",
        base_sentence,
        {**preferences, "war_security": 11}
    ),
    (
        "Missing preference",
        base_sentence,
        {"war_security": 7, "body_image": 5}
    )
]

for name, sentence, user_preferences in invalid_cases:

    try:
        decide_action(sentence, user_preferences)

    except ValueError:
        print(f"PASS: {name}")

    else:
        raise AssertionError(
            f"{name}: invalid input was accepted"
        )


# Minimum user sensitivity
assert decide_action(
    {**base_sentence, "sensitivity_score": 10},
    {**preferences, "war_security": 0}
) == "keep"

print("PASS: Minimum user sensitivity")


# Maximum user sensitivity
assert decide_action(
    {**base_sentence, "sensitivity_score": 1},
    {**preferences, "war_security": 10}
) == "hide"

print("PASS: Maximum user sensitivity")

print("\nAll 23 tests passed!")