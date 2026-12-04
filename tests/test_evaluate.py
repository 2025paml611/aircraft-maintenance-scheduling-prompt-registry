from __future__ import annotations

import pytest
from pydantic import ValidationError

from eval.evaluate import (
    AdapterError,
    MockAdapter,
    parse_json,
    strip_reasoning,
)
from eval.metrics import percentile, set_f1, task_quality_score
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
