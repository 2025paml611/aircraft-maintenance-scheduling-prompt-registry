from __future__ import annotations

import pytest
from pydantic import ValidationError

from eval.evaluate import (
    AdapterError,
    MockAdapter,
    parse_json,
    strip_reasoning,
)
from eval.metrics import percentile, set_f1, task_metrics, task_quality_score
from schemas.prompts import PlanningIntakeOutput


def test_strict_json_rejects_invalid_output() -> None:
    with pytest.raises(ValueError, match="strict JSON parsing"):
        parse_json("not json")


def test_reasoning_wrapper_is_removed_before_json_parse() -> None:
    text = "<think>analysis hidden</think>\n{\"facts\":[],\"unknowns\":[],\"conflicts\":[],\"human_review_required\":true}"
    assert parse_json(text)["human_review_required"] is True


def test_json_parser_preserves_nested_objects() -> None:
    assert parse_json('{"outer":{"inner":1}}') == {"outer": {"inner": 1}}


def test_invalid_output_can_remain_visible_to_pydantic() -> None:
    with pytest.raises(ValidationError):
        PlanningIntakeOutput.model_validate(
            {"facts": [], "unknowns": [], "conflicts": [], "human_review_required": False}
        )


def test_mock_adapter_does_not_fabricate_results() -> None:
    adapter = MockAdapter("test-model")
    with pytest.raises(AdapterError, match="mock adapter"):
        adapter.generate("system", "user", type("P", (), {"temperature": 0})())


def test_latency_percentiles_are_deterministic() -> None:
    assert percentile([10, 20, 30, 40], 0.50) == 25
    assert percentile([10, 20, 30, 40], 0.95) == 38.5


def test_set_f1_counts_missing_and_extra_items() -> None:
    assert set_f1({"A", "B"}, {"A", "B", "C"}) == 0.8
    assert set_f1(set(), set()) == 1.0


def test_schedule_review_quality_checks_tasks_reasons_and_invariants() -> None:
    expected = {
        "task_reviews": [
            {
                "task_id": "SYN-TASK-001",
                "classification": "unassigned",
                "explanation": "Missing due data.",
                "cited_scheduler_reasons": ["missing_due_data"],
            }
        ],
        "open_questions": [],
        "scheduler_assignments_unchanged": True,
        "human_review_required": True,
    }
    assert task_quality_score("schedule_review", expected, expected) == 1.0


def test_quality_score_handles_unhashable_values_in_invalid_model_output() -> None:
    expected_intake = {
        "facts": [
            {
                "category": "constraint",
                "subject_id": None,
                "value": "hours",
                "source_quote": "hours",
            }
        ]
    }
    invalid_intake = {
        "facts": [
            {
                "category": "constraint",
                "subject_id": None,
                "value": ["hours"],
                "source_quote": {"quote": "hours"},
            }
        ]
    }
    assert (
        task_quality_score("planning_intake", invalid_intake, expected_intake)
        == 0.0
    )

    expected_review = {
        "task_reviews": [
            {"task_id": "SYN-TASK-001", "cited_scheduler_reasons": ["missing_due_data"]}
        ],
        "scheduler_assignments_unchanged": True,
        "human_review_required": True,
    }
    invalid_review = {
        "task_reviews": [
            {
                "task_id": ["SYN-TASK-001"],
                "cited_scheduler_reasons": [{"reason": "missing_due_data"}],
            }
        ],
        "scheduler_assignments_unchanged": True,
        "human_review_required": True,
    }
    assert task_quality_score("schedule_review", invalid_review, expected_review) == pytest.approx(
        1 / 3
    )


def test_task_metrics_score_exact_fact_set_precision_and_recall() -> None:
    fact = {
        "category": "constraint",
        "subject_id": "SYN-TASK-001",
        "value": "wait",
        "source_quote": "wait",
    }
    expected = {"facts": [fact, {**fact, "value": "delay"}]}

    metrics = task_metrics("planning_intake", {"facts": [fact]}, expected)

    assert metrics["fact_precision"] == 1
    assert metrics["fact_recall"] == 0.5
    assert metrics["fact_f1"] == pytest.approx(2 / 3)


def test_due_status_metrics_measure_label_and_citation_f1() -> None:
    expected = {
        "status": "DUE_NOW",
        "cited_values": ["current_utilization_hours", "due_at_utilization_hours"],
    }
    actual = {
        "status": "DUE_NOW",
        "cited_values": ["current_utilization_hours"],
    }

    metrics = task_metrics("due_status_explain", actual, expected)

    assert metrics["status_accuracy"] == 1
    assert metrics["citation_precision"] == 1
    assert metrics["citation_recall"] == 0.5
    assert metrics["citation_f1"] == pytest.approx(2 / 3)
    assert metrics["structured_score"] == pytest.approx(5 / 6)


def test_schedule_review_metrics_measure_coverage_class_and_reason_codes() -> None:
    expected = {
        "task_reviews": [
            {
                "task_id": "SYN-TASK-001",
                "classification": "candidate_assignment",
                "cited_scheduler_reasons": [],
            },
            {
                "task_id": "SYN-TASK-002",
                "classification": "unassigned",
                "cited_scheduler_reasons": ["PART_UNAVAILABLE"],
            },
        ],
        "scheduler_assignments_unchanged": True,
        "human_review_required": True,
    }
    actual = {
        **expected,
        "task_reviews": [
            expected["task_reviews"][0],
            {
                **expected["task_reviews"][1],
                "classification": "input_review",
            },
        ],
    }

    metrics = task_metrics("schedule_review", actual, expected)

    assert metrics["task_coverage_f1"] == 1
    assert metrics["classification_accuracy"] == 0.5
    assert metrics["reason_f1"] == 1
    assert metrics["invariants_pass"] == 1
    assert metrics["structured_score"] == pytest.approx(0.875)


def test_handover_metrics_score_blocker_reasons_separately_from_ids() -> None:
    expected = {
        "scheduled_task_ids": ["SYN-TASK-001"],
        "unassigned_task_ids": ["SYN-TASK-002"],
        "blockers": [{"task_id": "SYN-TASK-002", "reasons": ["PART_UNAVAILABLE"]}],
        "human_review_required": True,
    }
    actual = {
        **expected,
        "blockers": [{"task_id": "SYN-TASK-002", "reasons": ["NO_COMPATIBLE_BAY"]}],
    }

    metrics = task_metrics("planner_handover", actual, expected)

    assert metrics["scheduled_id_f1"] == 1
    assert metrics["unassigned_id_f1"] == 1
    assert metrics["blocker_reason_f1"] == 0
    assert metrics["human_review_pass"] == 1
    assert metrics["structured_score"] == 0.75
