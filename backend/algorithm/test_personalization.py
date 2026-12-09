import unittest
from copy import deepcopy

from .demo import load_demo, demo_rewrite, HIGH, LOW
from .personalization import personalize_article
from .verification import SEMANTIC_FIELDS, verify_structure


def _mock_pass_verifier(article, candidate, preferences):

    # Test double only. NEVER use this in the live app.
    return {
        key: True
        for key in SEMANTIC_FIELDS
    }


class PersonalizationTests(unittest.TestCase):

    def setUp(self):
        self.article = load_demo()

    def test_two_profiles(self):

        high = personalize_article(
            self.article, HIGH, demo_rewrite
        )

        low = personalize_article(
            self.article, LOW, demo_rewrite
        )

        self.assertEqual(
            high["verification_status"], "pending"
        )

        self.assertEqual(
            low["verification_status"], "pending"
        )

        self.assertTrue(
            high["verification"]["structural_checks_passed"]
        )

        self.assertTrue(
            low["verification"]["structural_checks_passed"]
        )

        self.assertEqual(
            [x["action"] for x in high["changes"]],
            ["rewrite", "rewrite", "rewrite", "hide"]
        )

        self.assertEqual(low["changes"], [])

        self.assertNotEqual(
            high["adapted_title"],
            low["adapted_title"]
        )

        self.assertNotEqual(
            high["adapted_text"],
            low["adapted_text"]
        )

        self.assertIn("09:00", high["adapted_text"])

        self.assertIn(
            self.article["analysis"]["sentences"][-1]["text"],
            high["adapted_text"]
        )

        self.assertNotIn(
            self.article["analysis"]["sentences"][3]["text"],
            high["adapted_text"]
        )

        self.assertEqual(
            low["adapted_text"],
            self.article["original_text"]
        )

        self.assertTrue(
            all(
                set(c) == {"sentence_id", "action"}
                for c in high["changes"]
            )
        )

    def test_no_mutation(self):

        original = deepcopy(self.article)
        preferences = deepcopy(HIGH)

        personalize_article(
            self.article, preferences, demo_rewrite
        )

        self.assertEqual(self.article, original)
        self.assertEqual(preferences, HIGH)

    def test_permission_required(self):

        self.article["processing_allowed"] = False

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_missing_analysis(self):

        self.article["analysis"] = None

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_omitted_sentence(self):

        del self.article["analysis"]["sentences"][3]

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_duplicate_id(self):

        self.article["analysis"]["sentences"][2][
            "sentence_id"
        ] = "s1"

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_changed_original_sentence(self):

        self.article["analysis"]["sentences"][1][
            "text"
        ] = "שונה."

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_changed_original_headline(self):

        self.article["analysis"]["sentences"][0][
            "text"
        ] = "כותרת אחרת"

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_wrong_entity_structure(self):

        self.article["analysis"]["sentences"][1][
            "hard_entities"
        ] = ["09:00"]

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_invalid_claim_type(self):

        self.article["analysis"]["sentences"][1][
            "claim_type"
        ] = []

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite
            )
        )

    def test_missing_rewriter(self):

        result = personalize_article(
            self.article, HIGH
        )

        self.assertEqual(
            result["verification_status"], "pending"
        )

        self.assertIsNone(result["adapted_title"])
        self.assertIsNone(result["adapted_text"])

    def test_rewriter_exception(self):

        def broken(*args):
            raise RuntimeError("private details")

        result = personalize_article(
            self.article, HIGH, broken
        )

        self.assert_failed(result)

        self.assertNotIn(
            "private details", str(result)
        )

    def test_rewriter_returns_none(self):

        self.assert_failed(
            personalize_article(
                self.article,
                HIGH,
                lambda *args: None
            )
        )

    def test_unchanged_rewrite(self):

        self.assert_failed(
            personalize_article(
                self.article,
                HIGH,
                lambda s, p: s["text"]
            )
        )

    def test_changed_time(self):

        def incorrect(sentence, prefs):

            return demo_rewrite(
                sentence, prefs
            ).replace("09:00", "10:00")

        result = personalize_article(
            self.article, HIGH, incorrect
        )

        self.assert_failed(result)

        self.assertIn(
            "s1:digit_tokens_changed",
            result["verification"]["errors"]
        )

    def test_new_number(self):

        def incorrect(sentence, prefs):

            return demo_rewrite(
                sentence, prefs
            ) + " 42"

        self.assert_failed(
            personalize_article(
                self.article, HIGH, incorrect
            )
        )

    def test_missing_named_entity(self):

        self.article["analysis"]["sentences"][2][
            "hard_entities"
        ] = [
            {
                "type": "organization",
                "value": "הרשויות"
            }
        ]

        def incorrect(sentence, prefs):

            if sentence["sentence_id"] == "s2":
                return "לפי הדיווח, לא היו נפגעים."

            return demo_rewrite(sentence, prefs)

        self.assert_failed(
            personalize_article(
                self.article, HIGH, incorrect
            )
        )

    def test_semantic_check_is_not_implied_by_number_check(self):

        def incorrect(sentence, prefs):

            if sentence["sentence_id"] == "s2":
                return "לפי דיווח הרשויות, היו נפגעים."

            return demo_rewrite(sentence, prefs)

        result = personalize_article(
            self.article, HIGH, incorrect
        )

        self.assertTrue(
            result["verification"]["structural_checks_passed"]
        )

        self.assertEqual(
            result["verification_status"], "pending"
        )

        self.assert_failed(
            personalize_article(
                self.article,
                HIGH,
                incorrect,
                lambda *args: {
                    **_mock_pass_verifier(*args),
                    "essential_facts_preserved": False
                }
            )
        )

    def test_incomplete_semantic_report(self):

        self.assert_failed(
            personalize_article(
                self.article,
                HIGH,
                demo_rewrite,
                lambda *args: {
                    "source_supported": True
                }
            )
        )

    def test_string_true_not_accepted(self):

        self.assert_failed(
            personalize_article(
                self.article,
                HIGH,
                demo_rewrite,
                lambda *args: {
                    key: "true"
                    for key in SEMANTIC_FIELDS
                }
            )
        )

    def test_semantic_verifier_error(self):

        def broken(*args):
            raise RuntimeError("private details")

        self.assert_failed(
            personalize_article(
                self.article, HIGH, demo_rewrite, broken
            )
        )

    def test_trusted_callback_path_mock_only(self):

        result = personalize_article(
            self.article,
            HIGH,
            demo_rewrite,
            _mock_pass_verifier
        )

        self.assertEqual(
            result["verification_status"], "passed"
        )

        self.assertEqual(
            result["verification"]["semantic_check"],
            "passed"
        )

    def test_reject_changed_keep(self):

        sentences = self.article["analysis"]["sentences"]

        records = [
            {
                "sentence_id": s["sentence_id"],
                "action": "keep",
                "text": s["text"]
            }
            for s in sentences
        ]

        records[-1]["text"] = "הנחיה שונה."

        report = verify_structure(
            sentences, records, LOW
        )

        self.assertFalse(
            report["structural_checks_passed"]
        )

        self.assertIn(
            "s4:keep_changed", report["errors"]
        )

    def assert_failed(self, result):

        self.assertEqual(
            result["verification_status"], "failed"
        )

        self.assertIsNone(result["adapted_title"])
        self.assertIsNone(result["adapted_text"])


if __name__ == "__main__":
    unittest.main()