"""Local fictional demonstration without API tokens."""

import json
from pathlib import Path

from .personalization import personalize_article


HIGH = {
    "war_security": 8,
    "sexual_harm_violence": 8,
    "body_image": 7,
}

LOW = {
    "war_security": 1,
    "sexual_harm_violence": 2,
    "body_image": 1,
}


def load_demo():

    path = Path(__file__).with_name("demo_article.json")

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def demo_rewrite(sentence, preferences):

    replacements = {
        "headline": "התרעה ביטחונית באזור לדוגמה",

        "s1": "באזור לדוגמה הופעלה התרעה בשעה 09:00.",

        "s2": "לפי דיווח הרשויות, לא היו נפגעים.",
    }

    return replacements[sentence["sentence_id"]]


if __name__ == "__main__":

    for label, profile in (
        ("HIGH", HIGH),
        ("LOW", LOW)
    ):

        result = personalize_article(
            load_demo(),
            profile,
            rewrite_sentence=demo_rewrite
        )

        print(
            f"\n{label} — FICTIONAL DEMO / INTERNAL PREVIEW"
        )

        print(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=2
            )
        )