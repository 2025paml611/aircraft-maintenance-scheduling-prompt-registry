from __future__ import annotations

import json
from pathlib import Path

from data.validate_golden_set import validate


GOLDEN_SET = Path(__file__).resolve().parents[1] / "data" / "golden_set.jsonl"


def test_golden_set_meets_phase_four_requirements() -> None:
    count, edge_count = validate(GOLDEN_SET)

    assert count == 24
    assert edge_count >= 6

    with GOLDEN_SET.open("r", encoding="utf-8") as handle:
        cases = [json.loads(line) for line in handle if line.strip()]

    assert len({case["case_id"] for case in cases}) == 24
    assert {
        case["prompt_task"] for case in cases
    } == {
        "planning_intake",
        "due_status_explain",
        "schedule_review",
        "planner_handover",
    }
    heldout = [case for case in cases if case["split"] == "heldout"]
    development = [case for case in cases if case["split"] == "development"]
    assert heldout
    assert development
