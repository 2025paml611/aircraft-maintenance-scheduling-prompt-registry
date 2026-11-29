from __future__ import annotations

import pytest
from pydantic import ValidationError

from eval.evaluate import (
    AdapterError,
    MockAdapter,
    parse_json,
    strip_reasoning,
)
from eval.metrics import percentile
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
