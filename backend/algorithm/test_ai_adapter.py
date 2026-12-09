import json
import unittest
from types import SimpleNamespace as NS

from .ai_adapter import OpenAIAdapter
from .demo import HIGH, load_demo, demo_rewrite
from .personalization import personalize_article
from .verification import SEMANTIC_FIELDS


class FakeClient:

    def __init__(self, responses):

        self.responses = iter(responses)
        self.requests = []

        self.chat = NS(
            completions=NS(create=self.create)
        )

    def create(self, **kwargs):

        self.requests.append(kwargs)

        data, finish, refusal = next(self.responses)

        return NS(
            choices=[
                NS(
                    finish_reason=finish,
                    message=NS(
                        content=json.dumps(data),
                        refusal=refusal
                    )
                )
            ]
        )


def reply(data, finish="stop", refusal=None):
    return (data, finish, refusal)


class AdapterTests(unittest.TestCase):

    def test_mocked_full_pipeline(self):

        article = load_demo()

        article["private_marker"] = "DO_NOT_SEND"

        source = article["analysis"]["sentences"]

        replies = [
            reply({
                "can_rewrite": True,
                "text": demo_rewrite(s, HIGH)
            })
            for s in source[:3]
        ]

        replies.append(
            reply({
                k: True
                for k in SEMANTIC_FIELDS
            })
        )

        client = FakeClient(replies)

        adapter = OpenAIAdapter(
            client,
            verification_model="test-verifier"
        )

        result = personalize_article(
            article,
            {**HIGH, "display_name": "PRIVATE_NAME"},
            adapter.rewrite_sentence,
            adapter.verify_semantics
        )

        # Mocked verdict only.
        self.assertEqual(
            result["verification_status"], "passed"
        )

        self.assertEqual(len(client.requests), 4)

        self.assertEqual(
            client.requests[-1]["model"],
            "test-verifier"
        )

        self.assertTrue(
            all(
                r["response_format"]["json_schema"]["strict"]
                for r in client.requests
            )
        )

        self.assertTrue(
            all(
                r["store"] is False
                for r in client.requests
            )
        )

        self.assertNotIn(
            "DO_NOT_SEND", str(client.requests)
        )

        self.assertNotIn(
            "PRIVATE_NAME", str(client.requests)
        )

        self.assertEqual(
            result["preferences_snapshot"], HIGH
        )

    def test_refusal(self):

        client = FakeClient([
            reply({}, refusal="refused")
        ])

        adapter = OpenAIAdapter(client)

        result = personalize_article(
            load_demo(),
            HIGH,
            adapter.rewrite_sentence
        )

        self.assertEqual(
            result["verification_status"], "failed"
        )

        self.assertIsNone(result["adapted_text"])

    def test_incomplete_response(self):

        client = FakeClient([
            reply({}, finish="length")
        ])

        adapter = OpenAIAdapter(client)

        with self.assertRaises(ValueError):

            adapter.rewrite_sentence(
                load_demo()["analysis"]["sentences"][0],
                HIGH
            )

    def test_no_rewrite_available(self):

        client = FakeClient([
            reply({
                "can_rewrite": False,
                "text": ""
            })
        ])

        adapter = OpenAIAdapter(client)

        with self.assertRaises(ValueError):

            adapter.rewrite_sentence(
                load_demo()["analysis"]["sentences"][0],
                HIGH
            )

    def test_unapproved_article_never_sent(self):

        article = load_demo()

        article["processing_allowed"] = False

        client = FakeClient([])

        adapter = OpenAIAdapter(client)

        result = personalize_article(
            article,
            HIGH,
            adapter.rewrite_sentence
        )

        self.assertEqual(
            result["verification_status"], "failed"
        )

        self.assertEqual(client.requests, [])


if __name__ == "__main__":
    unittest.main()