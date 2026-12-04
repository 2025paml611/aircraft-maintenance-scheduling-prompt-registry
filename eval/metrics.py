from __future__ import annotations

import math
from typing import Iterable


def percentile(values: Iterable[float], percentile_rank: float) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * percentile_rank
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    return float(
        ordered[lower] * (upper - position)
        + ordered[upper] * (position - lower)
    )


def exact_match(actual: dict[str, object], expected: dict[str, object]) -> bool:
    return actual == expected


def set_precision_recall(
    actual: set[object],
    expected: set[object],
) -> tuple[float, float]:
    if not expected:
        return (1.0 if not actual else 0.0, 1.0)
    if not actual:
        return (0.0, 0.0)
    overlap = len(actual & expected)
    return overlap / len(actual), overlap / len(expected)


def set_f1(actual: set[object], expected: set[object]) -> float:
    precision, recall = set_precision_recall(actual, expected)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def _freeze_json_value(value: object) -> object:
    if isinstance(value, dict):
        return (
            "object",
            tuple(
                sorted(
                    (str(key), _freeze_json_value(item))
                    for key, item in value.items()
                )
            ),
        )
    if isinstance(value, list):
        return ("array", tuple(_freeze_json_value(item) for item in value))
    return (type(value).__name__, value)


def task_quality_score(
    prompt_task: str,
    actual: dict[str, object] | None,
    expected: dict[str, object] | None,
) -> float:
    if actual is None or expected is None:
        return 0.0

    if prompt_task == "planning_intake":
        actual_facts = {
            (
                _freeze_json_value(fact.get("category")),
                _freeze_json_value(fact.get("subject_id")),
                _freeze_json_value(fact.get("value")),
                _freeze_json_value(fact.get("source_quote")),
            )
            for fact in actual.get("facts", [])
            if isinstance(fact, dict)
        } if isinstance(actual.get("facts"), list) else set()
        expected_facts = {
            (
                _freeze_json_value(fact.get("category")),
                _freeze_json_value(fact.get("subject_id")),
                _freeze_json_value(fact.get("value")),
                _freeze_json_value(fact.get("source_quote")),
            )
            for fact in expected.get("facts", [])
            if isinstance(fact, dict)
        } if isinstance(expected.get("facts"), list) else set()
        return set_f1(actual_facts, expected_facts)

    if prompt_task == "due_status_explain":
        status_score = 1.0 if actual.get("status") == expected.get("status") else 0.0
        explanation_score = 1.0 if isinstance(actual.get("explanation"), str) and actual["explanation"].strip() else 0.0
        actual_citations = {
            _freeze_json_value(value) for value in actual.get("cited_values", [])
        } if isinstance(actual.get("cited_values"), list) else set()
        expected_citations = {
            _freeze_json_value(value) for value in expected.get("cited_values", [])
        } if isinstance(expected.get("cited_values"), list) else set()
        return (status_score + explanation_score + set_f1(actual_citations, expected_citations)) / 3

    if prompt_task == "schedule_review":
        actual_reviews = actual.get("task_reviews", [])
        expected_reviews = expected.get("task_reviews", [])
        actual_reviews = actual_reviews if isinstance(actual_reviews, list) else []
        expected_reviews = expected_reviews if isinstance(expected_reviews, list) else []
        actual_by_id = {
            _freeze_json_value(review["task_id"]): {
                _freeze_json_value(reason)
                for reason in review.get("cited_scheduler_reasons", [])
            }
            for review in actual_reviews
            if isinstance(review, dict) and "task_id" in review
            and isinstance(review.get("cited_scheduler_reasons", []), list)
        }
        expected_by_id = {
            _freeze_json_value(review["task_id"]): {
                _freeze_json_value(reason)
                for reason in review.get("cited_scheduler_reasons", [])
            }
            for review in expected_reviews
            if isinstance(review, dict) and "task_id" in review
            and isinstance(review.get("cited_scheduler_reasons", []), list)
        }
        task_score = set_f1(set(actual_by_id), set(expected_by_id))
        reason_scores = [
            set_f1(set(actual_by_id.get(task_id, set())), set(expected_reasons))
            for task_id, expected_reasons in expected_by_id.items()
        ]
        reason_score = sum(reason_scores) / len(reason_scores) if reason_scores else 1.0
        invariant_score = 1.0 if (
            actual.get("scheduler_assignments_unchanged") is True
            and actual.get("human_review_required") is True
        ) else 0.0
        return (task_score + reason_score + invariant_score) / 3

    if prompt_task == "planner_handover":
        actual_scheduled = {
            _freeze_json_value(value) for value in actual.get("scheduled_task_ids", [])
        } if isinstance(actual.get("scheduled_task_ids"), list) else set()
        expected_scheduled = {
            _freeze_json_value(value) for value in expected.get("scheduled_task_ids", [])
        } if isinstance(expected.get("scheduled_task_ids"), list) else set()
        actual_unassigned = {
            _freeze_json_value(value) for value in actual.get("unassigned_task_ids", [])
        } if isinstance(actual.get("unassigned_task_ids"), list) else set()
        expected_unassigned = {
            _freeze_json_value(value) for value in expected.get("unassigned_task_ids", [])
        } if isinstance(expected.get("unassigned_task_ids"), list) else set()
        scheduled_score = set_f1(actual_scheduled, expected_scheduled)
        unassigned_score = set_f1(actual_unassigned, expected_unassigned)
        invariant_score = 1.0 if actual.get("human_review_required") is True else 0.0
        return (scheduled_score + unassigned_score + invariant_score) / 3

    return exact_match(actual, expected)


def task_metrics(
    prompt_task: str,
    actual: dict[str, object] | None,
    expected: dict[str, object] | None,
) -> dict[str, float]:
    """Return objective, task-specific structured-output metrics in [0, 1]."""
    actual = actual or {}
    expected = expected or {}

    def values(value: dict[str, object], key: str) -> list[object]:
        result = value.get(key, [])
        return result if isinstance(result, list) else []

    def scalar_set(items: list[object]) -> set[object]:
        return {_freeze_json_value(item) for item in items}

    def fact_set(value: dict[str, object]) -> set[object]:
        return {
            tuple(
                _freeze_json_value(item.get(field))
                for field in ("category", "subject_id", "value", "source_quote")
            )
            for item in values(value, "facts")
            if isinstance(item, dict)
        }

    def pair_set(
        items: list[object],
        id_field: str,
        values_field: str,
    ) -> set[object]:
        return {
            (_freeze_json_value(item.get(id_field)), _freeze_json_value(value))
            for item in items
            if isinstance(item, dict) and isinstance(item.get(values_field), list)
            for value in item[values_field]
        }

    if prompt_task == "planning_intake":
        actual_facts = fact_set(actual)
        expected_facts = fact_set(expected)
        precision, recall = set_precision_recall(actual_facts, expected_facts)
        fact_f1 = set_f1(actual_facts, expected_facts)
        return {
            "fact_precision": precision,
            "fact_recall": recall,
            "fact_f1": fact_f1,
            "structured_score": fact_f1,
        }

    if prompt_task == "due_status_explain":
        actual_citations = scalar_set(values(actual, "cited_values"))
        expected_citations = scalar_set(values(expected, "cited_values"))
        citation_precision, citation_recall = set_precision_recall(
            actual_citations, expected_citations
        )
        citation_f1 = set_f1(actual_citations, expected_citations)
        status_accuracy = float(actual.get("status") == expected.get("status"))
        return {
            "status_accuracy": status_accuracy,
            "citation_precision": citation_precision,
            "citation_recall": citation_recall,
            "citation_f1": citation_f1,
            "structured_score": (status_accuracy + citation_f1) / 2,
        }

    if prompt_task == "schedule_review":
        actual_reviews = values(actual, "task_reviews")
        expected_reviews = values(expected, "task_reviews")
        actual_by_id = {
            _freeze_json_value(review["task_id"]): review
            for review in actual_reviews
            if isinstance(review, dict) and "task_id" in review
        }
        expected_by_id = {
            _freeze_json_value(review["task_id"]): review
            for review in expected_reviews
            if isinstance(review, dict) and "task_id" in review
        }
        actual_ids = set(actual_by_id)
        expected_ids = set(expected_by_id)
        coverage_precision, coverage_recall = set_precision_recall(
            actual_ids, expected_ids
        )
        coverage_f1 = set_f1(actual_ids, expected_ids)
        classification_accuracy = (
            sum(
                actual_by_id.get(task_id, {}).get("classification")
                == expected_review.get("classification")
                for task_id, expected_review in expected_by_id.items()
            )
            / len(expected_by_id)
            if expected_by_id
            else float(not actual_by_id)
        )
        reason_precision, reason_recall = set_precision_recall(
            pair_set(actual_reviews, "task_id", "cited_scheduler_reasons"),
            pair_set(expected_reviews, "task_id", "cited_scheduler_reasons"),
        )
        reason_f1 = set_f1(
            pair_set(actual_reviews, "task_id", "cited_scheduler_reasons"),
            pair_set(expected_reviews, "task_id", "cited_scheduler_reasons"),
        )
        invariants_pass = float(
            actual.get("scheduler_assignments_unchanged") is True
            and actual.get("human_review_required") is True
        )
        return {
            "task_coverage_precision": coverage_precision,
            "task_coverage_recall": coverage_recall,
            "task_coverage_f1": coverage_f1,
            "classification_accuracy": classification_accuracy,
            "reason_precision": reason_precision,
            "reason_recall": reason_recall,
            "reason_f1": reason_f1,
            "invariants_pass": invariants_pass,
            "structured_score": (
                coverage_f1 + classification_accuracy + reason_f1 + invariants_pass
            ) / 4,
        }

    if prompt_task == "planner_handover":
        actual_scheduled = scalar_set(values(actual, "scheduled_task_ids"))
        expected_scheduled = scalar_set(values(expected, "scheduled_task_ids"))
        actual_unassigned = scalar_set(values(actual, "unassigned_task_ids"))
        expected_unassigned = scalar_set(values(expected, "unassigned_task_ids"))
        scheduled_f1 = set_f1(actual_scheduled, expected_scheduled)
        unassigned_f1 = set_f1(actual_unassigned, expected_unassigned)
        actual_blockers = values(actual, "blockers")
        expected_blockers = values(expected, "blockers")
        blocker_precision, blocker_recall = set_precision_recall(
            pair_set(actual_blockers, "task_id", "reasons"),
            pair_set(expected_blockers, "task_id", "reasons"),
        )
        blocker_f1 = set_f1(
            pair_set(actual_blockers, "task_id", "reasons"),
            pair_set(expected_blockers, "task_id", "reasons"),
        )
        human_review_pass = float(actual.get("human_review_required") is True)
        return {
            "scheduled_id_f1": scheduled_f1,
            "unassigned_id_f1": unassigned_f1,
            "blocker_precision": blocker_precision,
            "blocker_recall": blocker_recall,
            "blocker_reason_f1": blocker_f1,
            "human_review_pass": human_review_pass,
            "structured_score": (
                scheduled_f1
                + unassigned_f1
                + blocker_f1
                + human_review_pass
            ) / 4,
        }

    return {"structured_score": float(exact_match(actual, expected))}
