"""Offline tests for the feed that readers receive."""
import json
import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend.live import CATEGORY_MAPPING, VERSION, choose_variant, feed, signature, summarize, support_for
from backend import features, live
from backend.more_stories import ANCHORS, MORE_STORIES
from backend.newsroom import DIGITAL_URL, STORIES, TOPICS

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

    def test_version_rejected_by_an_editor_is_skipped(self):
        for title in live.REJECTED_TITLES:
            variants = self.variants(0, 6, 8)
            variants[signature(self.sentences, self.levels[6])]["adapted_title"] = title + "."
            chosen = choose_variant(variants, self.sentences, self.levels[6])
            self.assertEqual(chosen["adapted_title"], "v8")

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


class BriefTests(unittest.TestCase):

    def test_short_bulletins_are_not_shown(self):
        text = "שוטרים נפצעו בהפגנה."
        sentences = [sentence("headline", "מבזק חדשות"), sentence("s1", text)]
        base = dict(adapted_title="מבזק חדשות", adapted_text=text, changes=[], verification_status="passed",
                    verification=dict(structural_checks_passed=True, semantic_check="passed"))
        row = dict(id="1", title="מבזק חדשות", original_text=text, source_name=live.WIKI,
                   source_url="https://example.com/a", content_type="excerpt", processing_allowed=True,
                   analysis_version=VERSION, attribution="", published_at=None, created_at="2026-12-23",
                   analysis=dict(sentences=sentences, variants={signature(sentences, NONE): base}))
        self.assertEqual(feed([row], NONE), [])
        with patch.object(live, "SHOW_BRIEFS", True):
            self.assertEqual(len(feed([row], NONE)), 1)


class MoreStoriesTests(unittest.TestCase):

    def test_links_and_topics(self):
        urls = [story[3] for story in STORIES + MORE_STORIES]
        self.assertEqual(len(urls), len(set(urls)))
        for _, topic, category, url, _, _ in MORE_STORIES:
            self.assertEqual(TOPICS[url], topic)
            self.assertTrue(category is None or category in CATEGORY_MAPPING)

    def test_inexact_ai_entities_do_not_block_a_story(self):
        """The real failure: the model returned a name that is not in the sentence."""
        def parse(messages, **kwargs):
            source = json.loads(messages[1]["content"])
            label = dict(category="neutral", sensitivity_score=0, essential=True, public_safety=False,
                         claim_type="reported_fact", essential_facts=[],
                         hard_entities=[dict(type="place", value="שם שלא מופיע")])
            parsed = SimpleNamespace(model_dump=lambda: {key: dict(label) for key in source})
            message = SimpleNamespace(refusal=None, parsed=parsed)
            return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=message)])

        adapter = SimpleNamespace(model="test", client=SimpleNamespace(chat=SimpleNamespace(
            completions=SimpleNamespace(parse=parse))))
        for _, _, _, url, title, body in MORE_STORIES:
            with self.subTest(title):
                row = dict(title=title, original_text=body, source_url=url, processing_allowed=True)
                analysis = features.indexed(row, adapter)
                found = {s["sentence_id"]: [e["value"] for e in s["hard_entities"]]
                         for s in analysis["sentences"] if s["hard_entities"]}
                self.assertEqual(found, ANCHORS[url])

    def test_each_story_reaches_the_feed_at_every_level(self):
        """Real preparation and feed code. Only the AI answers are replaced."""
        class FakeAI:
            def rewrite_sentence(self, item, preferences):
                return "ניסוח עדין: " + item["text"]

            def verify_semantics(self, *args):
                return dict(source_supported=True, essential_facts_preserved=True,
                            attribution_preserved=True, sensitivity_appropriate=True)

        for _, _, category, url, title, body in MORE_STORIES:
            lines = re.split(r"(?<=[.!?])\s+", body)
            sentences = [{**sentence(sid, text, category or "neutral", 6 if category else 0),
                          "claim_type": "reported_fact", "hard_entities": []}
                         for sid, text in [("headline", title)] + [(f"s{i}", x) for i, x in enumerate(lines, 1)]]
            row = dict(id="1", title=title, original_text=body, source_name="SafeNews", source_url=url,
                       content_type="full", processing_allowed=True, analysis_version=VERSION, attribution=url,
                       published_at=None, created_at="2026-12-23")
            with self.subTest(title), patch.object(features, "indexed", return_value={"sentences": sentences}):
                row["analysis"] = features.prepare(row, category, FakeAI(), lambda: 100)
                for level in range(11):
                    self.assertEqual(len(feed([row], dict.fromkeys(CATEGORY_MAPPING, level))), 1)


if __name__ == "__main__":
    unittest.main()
