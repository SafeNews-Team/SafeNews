"""Offline tests for the feed that readers receive."""
import unittest

from backend.live import CATEGORY_MAPPING, VERSION, choose_variant, feed, signature, summarize, support_for
from backend.newsroom import DIGITAL_URL

NONE = dict.fromkeys(CATEGORY_MAPPING, 0)


def sentence(sid, text, category="neutral", score=0):
    return dict(sentence_id=sid, text=text, category=category, sensitivity_score=score,
                essential=True, public_safety=False, essential_facts=[])


class SummaryTests(unittest.TestCase):

    def test_ends_with_a_whole_sentence(self):
        first, second = "א" * 100 + ".", "ב" * 100 + "."
        self.assertEqual(summarize(f"{first} {second}"), first)

    def test_joins_short_sentences(self):
        self.assertEqual(summarize("משפט ראשון. משפט שני."), "משפט ראשון. משפט שני.")

    def test_only_a_very_long_sentence_is_cut(self):
        summary = summarize("מילה " * 100)
        self.assertTrue(summary.endswith("…"))
        self.assertLessEqual(len(summary), 181)

    def test_empty_text(self):
        self.assertEqual(summarize(""), "")


class SupportTests(unittest.TestCase):

    def test_neutral_article_has_no_help_lines(self):
        self.assertEqual(support_for("technology", [sentence("s1", "חללית נחתה")]), [])

    def test_violence_without_sexual_harm(self):
        lines = support_for("security", [sentence("s1", "שוטרים נפצעו", "sexual_harm_violence", 5)])
        self.assertEqual(lines, ["emotional"])

    def test_sexual_harm(self):
        lines = support_for("general", [sentence("s1", "חשד לפגיעה מינית", "sexual_harm_violence", 5)])
        self.assertEqual(lines, ["sexual", "emotional"])


class VariantTests(unittest.TestCase):

    def setUp(self):
        category = "sexual_harm_violence"
        self.sentences = [sentence("headline", "כותרת", category, 6),
                          sentence("s1", "משפט", category, 4),
                          {**sentence("s2", "פרט", category, 5), "essential": False}]
        self.levels = [{**NONE, category: level} for level in range(11)]

    def variants(self, *levels):
        def result(level):
            return dict(adapted_title=f"v{level}", adapted_text="טקסט", verification_status="passed",
                        verification=dict(structural_checks_passed=True, semantic_check="passed"))
        return {signature(self.sentences, self.levels[n]): result(n) for n in levels}

    def test_article_stays_at_every_level(self):
        variants = self.variants(0, 8)
        shown = [choose_variant(variants, self.sentences, prefs)["adapted_title"] for prefs in self.levels]
        self.assertEqual(shown, ["v0"] * 5 + ["v8"] * 6)

    def test_never_shows_a_less_protected_version(self):
        self.assertIsNone(choose_variant(self.variants(0, 5), self.sentences, self.levels[10]))

    def test_closest_protected_version_wins(self):
        chosen = choose_variant(self.variants(0, 6, 8), self.sentences, self.levels[5])
        self.assertEqual(chosen["adapted_title"], "v6")

    def test_unverified_version_is_never_used(self):
        variants = self.variants(0, 8)
        variants[signature(self.sentences, self.levels[8])]["verification_status"] = "failed"
        self.assertIsNone(choose_variant(variants, self.sentences, self.levels[8]))

    def test_no_sensitivity_gets_only_the_original(self):
        self.assertIsNone(choose_variant(self.variants(8), self.sentences, NONE))


class FeedTests(unittest.TestCase):

    def test_feed_item_has_summary_and_help_lines(self):
        title, body = "איים להפיץ תמונות", "הוא איים להפיץ תמונות אינטימיות. הדיון נקבע למרץ."
        sentences = [sentence("headline", title),
                     sentence("s1", "הוא איים להפיץ תמונות אינטימיות.", "sexual_harm_violence", 6),
                     sentence("s2", "הדיון נקבע למרץ.")]
        base = dict(adapted_title=title, adapted_text=body, changes=[], verification_status="passed",
                    verification=dict(structural_checks_passed=True, semantic_check="passed"))
        row = dict(id="1", title=title, original_text=body, source_name="SafeNews", source_url=DIGITAL_URL,
                   content_type="full", processing_allowed=True, analysis_version=VERSION, attribution="",
                   published_at=None, created_at="2026-12-23",
                   analysis=dict(sentences=sentences, variants={signature(sentences, NONE): base}))
        item, = feed([row], NONE)
        self.assertEqual(item["summary"], body)
        self.assertEqual(item["support"], ["sexual", "online", "emotional"])


if __name__ == "__main__":
    unittest.main()
