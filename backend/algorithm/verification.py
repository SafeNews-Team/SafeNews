"""Conservative structural checks, NOT semantic fact verification."""

from collections import Counter
import re

from .decision import (
    decide_action,
    validate_inputs,
    validate_preferences,
)

CLAIM_TYPES = {
    "reported_fact",
    "attributed_claim",
    "opinion",
}

SEMANTIC_FIELDS = (
    "source_supported",
    "essential_facts_preserved",
    "attribution_preserved",
    "sensitivity_appropriate",
)


def normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def nonempty_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def digit_tokens(text: str) -> Counter:
    return Counter(
        re.findall(r"\d+(?:[.,:/-]\d+)*", text)
    )


def contains_entity(text: str, value: str) -> bool:
    value = normalize_whitespace(value)
    text = normalize_whitespace(text)

    if value[0].isdigit() or value[-1].isdigit():
        return re.search(
            r"(?<!\d)" + re.escape(value) + r"(?!\d)",
            text
        ) is not None

    return value in text


def validate_article(article: dict, preferences: dict) -> list:

    validate_preferences(preferences)

    if (
        not isinstance(article, dict)
        or article.get("processing_allowed") is not True
    ):
        raise ValueError("Article processing is not permitted")

    title = article.get("title")
    body = article.get("original_text")

    if not nonempty_text(title) or not nonempty_text(body):
        raise ValueError("Missing original title or body")

    analysis = article.get("analysis")

    sentences = (
        analysis.get("sentences")
        if isinstance(analysis, dict)
        else None
    )

    if not isinstance(sentences, list) or len(sentences) < 2:
        raise ValueError("Missing complete article analysis")

    for index, sentence in enumerate(sentences):

        validate_inputs(sentence, preferences)

        expected_id = (
            "headline" if index == 0 else f"s{index}"
        )

        if sentence["sentence_id"] != expected_id:
            raise ValueError(
                "Missing, duplicate or out-of-order sentence ID"
            )

        if not nonempty_text(sentence.get("text")):
            raise ValueError("Missing sentence text")

        claim_type = sentence.get("claim_type")

        if (
            not isinstance(claim_type, str)
            or claim_type not in CLAIM_TYPES
        ):
            raise ValueError("Invalid claim_type")

        entities = sentence.get("hard_entities")

        if not isinstance(entities, list) or any(
            not isinstance(entity, dict)
            or not nonempty_text(entity.get("type"))
            or not nonempty_text(entity.get("value"))
            for entity in entities
        ):
            raise ValueError("Invalid hard_entities")

    if normalize_whitespace(
        sentences[0]["text"]
    ) != normalize_whitespace(title):
        raise ValueError(
            "Analysis title differs from original title"
        )

    reconstructed = " ".join(
        sentence["text"] for sentence in sentences[1:]
    )

    if normalize_whitespace(
        reconstructed
    ) != normalize_whitespace(body):
        raise ValueError(
            "Analysis body differs from original body"
        )

    return sentences


def verify_structure(
    sentences: list,
    records: list,
    preferences: dict
) -> dict:

    errors = []
    changed_entities = []

    if len(sentences) != len(records):
        errors.append("sentence_count_mismatch")

    for sentence, record in zip(sentences, records):

        sid = sentence["sentence_id"]
        original = sentence["text"]
        action = record.get("action")
        text = record.get("text")

        if (
            record.get("sentence_id") != sid
            or action != decide_action(sentence, preferences)
        ):
            errors.append(f"{sid}:decision_mismatch")
            continue

        if action == "hide":

            if (
                text is not None
                or sentence["public_safety"]
                or sentence["essential"]
                or sentence["essential_facts"]
                or sid == "headline"
            ):
                errors.append(f"{sid}:invalid_hide")

            continue

        if not nonempty_text(text):
            errors.append(f"{sid}:missing_output")
            continue

        if action == "keep" and text != original:
            errors.append(f"{sid}:keep_changed")

        if (
            action == "rewrite"
            and normalize_whitespace(text)
            == normalize_whitespace(original)
        ):
            errors.append(f"{sid}:rewrite_unchanged")

        if digit_tokens(text) != digit_tokens(original):
            errors.append(f"{sid}:digit_tokens_changed")

        for entity in sentence["hard_entities"]:

            if not contains_entity(original, entity["value"]):
                errors.append(
                    f"{sid}:hard_entity_not_in_source"
                )

            if not contains_entity(text, entity["value"]):
                changed_entities.append({
                    "sentence_id": sid,
                    "type": entity["type"],
                })

                errors.append(
                    f"{sid}:hard_entity_not_found"
                )

    if not any(
        nonempty_text(record.get("text"))
        for record in records[1:]
    ):
        errors.append("empty_adapted_body")

    return {
        "structural_checks_passed": not errors,
        "errors": errors,
        "changed_entities": changed_entities,
        "semantic_check": "not_run",
        "missing_facts": None,
        "contradictions": None,
    }


def semantic_passed(report: dict) -> bool:

    return isinstance(report, dict) and all(
        report.get(field) is True
        for field in SEMANTIC_FIELDS
    )