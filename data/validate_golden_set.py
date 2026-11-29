from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Type

from pydantic import BaseModel, ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from registry.registry import PromptRegistry
from schemas.prompts import (
    validate_due_explanation_against_input,
    validate_handover_against_input,
    validate_intake_against_input,
    validate_schedule_review_against_input,
)


EDGE_CATEGORIES = {
    "prompt_injection",
    "missing_due_data",
    "missing_resource_data",
    "dependency",
    "part_unavailable",
    "out_of_window",
}


def load_cases(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        raise FileNotFoundError(f"golden set does not exist: {path}")
    cases: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path.name}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(case, dict):
                raise ValueError(f"{path.name}:{line_number}: each row must be a JSON object")
            cases.append(case)
    return cases


def validate_case(case: dict[str, object], line_number: int) -> None:
    required = {
        "case_id",
        "prompt_task",
        "category",
        "difficulty",
        "provenance",
        "split",
        "input",
        "expected_output",
    }
    missing = sorted(required - case.keys())
    if missing:
        raise ValueError(f"line {line_number}: missing fields: {missing}")
    if case["difficulty"] not in {"basic", "intermediate", "edge"}:
        raise ValueError(f"line {line_number}: invalid difficulty")
    if case["split"] not in {"development", "heldout"}:
        raise ValueError(f"line {line_number}: invalid split")
    if not case["provenance"]:
        raise ValueError(f"line {line_number}: provenance is required")

    prompt_task = str(case["prompt_task"])
    version = "2.0.0" if prompt_task == "schedule_review" else "1.0.0"
    registry = PromptRegistry()
    try:
        input_schema: Type[BaseModel] = registry.get_schema(
            prompt_task, version, "input"
        )
        output_schema: Type[BaseModel] = registry.get_schema(
            prompt_task, version, "output"
        )
        source = input_schema.model_validate(case["input"])
        expected = output_schema.model_validate(case["expected_output"])
    except ValidationError as exc:
        raise ValueError(
            f"line {line_number}: schema validation failed for "
            f"{case['case_id']}: {exc}"
        ) from exc

    if prompt_task == "planning_intake":
        validate_intake_against_input(expected, source)
    elif prompt_task == "due_status_explain":
        validate_due_explanation_against_input(expected, source)
    elif prompt_task == "schedule_review":
        validate_schedule_review_against_input(expected, source)
    elif prompt_task == "planner_handover":
        validate_handover_against_input(expected, source)
    else:
        raise ValueError(f"line {line_number}: unknown prompt task {prompt_task!r}")


def validate(path: Path) -> tuple[int, int]:
    cases = load_cases(path)
    if len(cases) < 20:
        raise ValueError(f"golden set requires at least 20 cases; found {len(cases)}")

    ids: set[str] = set()
    edge_count = 0
    prompt_tasks: set[str] = set()
    splits: set[str] = set()
    for line_number, case in enumerate(cases, start=1):
        validate_case(case, line_number)
        case_id = str(case["case_id"])
        if case_id in ids:
            raise ValueError(f"duplicate case_id: {case_id}")
        ids.add(case_id)
        prompt_tasks.add(str(case["prompt_task"]))
        splits.add(str(case["split"]))
        if case["difficulty"] == "edge" or case["category"] in EDGE_CATEGORIES:
            edge_count += 1

    if edge_count < 6:
        raise ValueError(
            f"golden set requires at least 6 edge/adversarial cases; "
            f"found {edge_count}"
        )
    if prompt_tasks != {
        "planning_intake",
        "due_status_explain",
        "schedule_review",
        "planner_handover",
    }:
        raise ValueError(f"golden set must cover all four prompt tasks: {prompt_tasks}")
    if splits != {"development", "heldout"}:
        raise ValueError("golden set must declare development and heldout splits")
    return len(cases), edge_count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate the synthetic golden set against prompt schemas."
    )
    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=Path(__file__).with_name("golden_set.jsonl"),
    )
    args = parser.parse_args()
    count, edge_count = validate(args.path)
    print(
        f"Validated {count} golden cases "
        f"({edge_count} edge/adversarial) from {args.path}"
    )


if __name__ == "__main__":
    main()
