import unittest

from .decision import decide_action


PREFERENCES = {
    "war_security": 7,
    "sexual_harm_violence": 3,
    "body_image": 5
}

BASE = {
    "sentence_id": "s1",
    "category": "war_security",
    "sensitivity_score": 8,
    "essential": False,
    "public_safety": False,
    "essential_facts": [],
}


class DecisionTests(unittest.TestCase):

    def test_decision_cases(self):

        cases = [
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
             {"essential_facts": ["Important fact"]},
             "rewrite"),

            ("Violence category",
             {
                 "category": "sexual_harm_violence",
                 "sensitivity_score": 6
             }, "keep"),

            ("Body image category",
             {
                 "category": "body_image",
                 "sensitivity_score": 6
             }, "hide"),
        ]

        for name, updates, expected in cases:

            with self.subTest(name=name):

                self.assertEqual(
                    decide_action(
                        {**BASE, **updates},
                        PREFERENCES
                    ),
                    expected
                )

    def test_invalid_cases(self):

        cases = [
            ({**BASE, "sensitivity_score": 15}, PREFERENCES),
            ({**BASE, "sensitivity_score": -2}, PREFERENCES),
            ({**BASE, "sensitivity_score": True}, PREFERENCES),
            ({**BASE, "category": "unknown"}, PREFERENCES),
            ({**BASE, "essential": "False"}, PREFERENCES),
            ({**BASE, "public_safety": 1}, PREFERENCES),
            ({**BASE, "essential_facts": "fact"}, PREFERENCES),
            (
                {
                    k: v for k, v in BASE.items()
                    if k != "sentence_id"
                },
                PREFERENCES
            ),
            (BASE, {**PREFERENCES, "war_security": 11}),
            (BASE, {"war_security": 7, "body_image": 5}),
            ({**BASE, "category": "war"}, PREFERENCES),
            ({**BASE, "essential_facts": [""]}, PREFERENCES),
            (BASE, {**PREFERENCES, "war_security": True}),
        ]

        for index, (sentence, preferences) in enumerate(cases):

            with self.subTest(case=index):

                with self.assertRaises(ValueError):
                    decide_action(sentence, preferences)

    def test_every_score_pair(self):

        for user in range(11):

            for score in range(11):

                with self.subTest(user=user, score=score):

                    actual = decide_action(
                        {**BASE, "sensitivity_score": score},
                        {**PREFERENCES, "war_security": user}
                    )

                    expected = (
                        "hide" if score > 10 - user
                        else "keep"
                    )

                    self.assertEqual(actual, expected)

    def test_zero_sentence_score(self):

        self.assertEqual(
            decide_action(
                {**BASE, "sensitivity_score": 0},
                {**PREFERENCES, "war_security": 10}
            ),
            "keep"
        )


if __name__ == "__main__":
    unittest.main()