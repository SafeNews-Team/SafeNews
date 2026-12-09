"""Server-only article personalization engine."""

from copy import deepcopy

from .decision import CATEGORY_MAPPING, decide_action

from .verification import (
    SEMANTIC_FIELDS,
    validate_article,
    verify_structure,
    semantic_passed,
)


def _result(
    status,
    preferences,
    changes=None,
    verification=None,
    title=None,
    body=None
):

    return {
        "adapted_title": title,
        "adapted_text": body,
        "changes": changes or [],

        "preferences_snapshot": {
            key: preferences[key]
            for key in CATEGORY_MAPPING
            if isinstance(preferences, dict)
            and type(preferences.get(key)) is int
            and 0 <= preferences[key] <= 10
        },

        "verification_status": status,
        "verification": verification or {},
    }


def personalize_article(
    article: dict,
    preferences: dict,
    rewrite_sentence=None,
    verify_semantics=None
) -> dict:

    try:
        sentences = validate_article(article, preferences)

    except ValueError as exc:

        return _result(
            "failed",
            preferences,
            verification={
                "structural_checks_passed": False,
                "errors": [str(exc)],
                "semantic_check": "not_run",
            }
        )

    preferences = {
        key: preferences[key]
        for key in CATEGORY_MAPPING
    }

    records = []
    changes = []

    for sentence in sentences:

        action = decide_action(sentence, preferences)
        sid = sentence["sentence_id"]

        if action != "keep":
            changes.append({
                "sentence_id": sid,
                "action": action,
            })

        if action == "keep":

            text = sentence["text"]

        elif action == "hide":

            text = None

        else:

            if rewrite_sentence is None:

                return _result(
                    "pending",
                    preferences,
                    changes,
                    {
                        "structural_checks_passed": None,
                        "semantic_check": "not_run",
                        "errors": [
                            "rewrite_provider_unavailable"
                        ],
                    }
                )

            try:

                text = rewrite_sentence(
                    deepcopy(sentence),
                    deepcopy(preferences)
                )

            except Exception:

                return _result(
                    "failed",
                    preferences,
                    changes,
                    {
                        "structural_checks_passed": None,
                        "semantic_check": "not_run",
                        "errors": ["rewrite_provider_failed"],
                    }
                )

        records.append({
            "sentence_id": sid,
            "action": action,
            "text": text,
        })

    verification = verify_structure(
        sentences,
        records,
        preferences
    )

    if not verification["structural_checks_passed"]:

        return _result(
            "failed",
            preferences,
            changes,
            verification
        )

    title = records[0]["text"]

    body = " ".join(
        record["text"]
        for record in records[1:]
        if record["text"] is not None
    )

    candidate = {
        "adapted_title": title,
        "adapted_text": body,
        "changes": changes,
    }

    if verify_semantics is None:

        verification["notes"] = [
            "Semantic and residual sensitivity checks still required"
        ]

        return _result(
            "pending",
            preferences,
            changes,
            verification,
            title,
            body
        )

    try:

        report = verify_semantics(
            deepcopy(article),
            deepcopy(candidate),
            deepcopy(preferences)
        )

    except Exception:

        verification["semantic_check"] = "error"

        verification["errors"].append(
            "semantic_verifier_failed"
        )

        return _result(
            "failed",
            preferences,
            changes,
            verification
        )

    verification["semantic_checks"] = {
        field: (
            report.get(field) is True
            if isinstance(report, dict)
            else False
        )
        for field in SEMANTIC_FIELDS
    }

    if not semantic_passed(report):

        verification["semantic_check"] = "failed"

        verification["errors"].append(
            "semantic_checks_not_all_passed"
        )

        return _result(
            "failed",
            preferences,
            changes,
            verification
        )

    verification["semantic_check"] = "passed"

    return _result(
        "passed",
        preferences,
        changes,
        verification,
        title,
        body
    )