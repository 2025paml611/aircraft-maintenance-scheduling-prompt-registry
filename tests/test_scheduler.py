from __future__ import annotations

import pytest
from pydantic import ValidationError

from schemas.scheduling import (
    DueStatus,
    PlanningInput,
    SlotPeriod,
    UnassignedReason,
)
from scheduler.planner import plan_schedule


def slot(day: int, period: SlotPeriod) -> dict[str, object]:
    return {"day": day, "period": period}


def task(
    task_id: str,
    *,
    due_at: float | None = 140,
    earliest_day: int = 1,
    duration_slots: int = 1,
    prerequisites: list[str] | None = None,
    part_id: str | None = None,
) -> dict[str, object]:
    return {
        "task_id": task_id,
        "aircraft_id": "SYN-AIR-001",
        "due_at_utilization_hours": due_at,
        "earliest_day": earliest_day,
        "duration_slots": duration_slots,
        "required_skill": "SYNTHETIC_SKILL_A",
        "required_bay_type": "SYNTHETIC_BAY_A",
        "required_parts": (
            [{"part_id": part_id, "quantity": 1}] if part_id is not None else []
        ),
        "prerequisite_task_ids": prerequisites or [],
    }


def planning_input(
    tasks: list[dict[str, object]],
    *,
    crew_slots: list[dict[str, object]] | None = None,
    bay_slots: list[dict[str, object]] | None = None,
    parts: list[dict[str, object]] | None = None,
    daily_usage: float | None = 10,
) -> PlanningInput:
    all_slots = [
        slot(day, period)
        for day in range(1, 6)
        for period in (SlotPeriod.AM, SlotPeriod.PM)
    ]
    return PlanningInput.model_validate(
        {
            "aircraft": [
                {
                    "aircraft_id": "SYN-AIR-001",
                    "current_utilization_hours": 100,
                    "projected_daily_utilization_hours": daily_usage,
                }
            ],
            "tasks": tasks,
            "crew": [
                {
                    "crew_id": "SYN-CREW-001",
                    "skill": "SYNTHETIC_SKILL_A",
                    "available_slots": crew_slots if crew_slots is not None else all_slots,
                }
            ],
            "bays": [
                {
                    "bay_id": "SYN-BAY-001",
                    "bay_type": "SYNTHETIC_BAY_A",
                    "available_slots": bay_slots if bay_slots is not None else all_slots,
                }
            ],
            "parts": parts or [],
        }
    )


def test_schedules_in_due_order_and_uses_earliest_slot() -> None:
    inputs = planning_input(
        [
            task("SYN-TASK-LATER", due_at=150),
            task("SYN-TASK-SOONER", due_at=110),
        ]
    )

    result = plan_schedule(inputs)

    assert [item.task_id for item in result.assignments] == [
        "SYN-TASK-SOONER",
        "SYN-TASK-LATER",
    ]
    assert [(item.day, item.periods) for item in result.assignments] == [
        (1, [SlotPeriod.AM]),
        (1, [SlotPeriod.PM]),
    ]


def test_two_slot_task_occupies_consecutive_periods() -> None:
    result = plan_schedule(planning_input([task("SYN-TASK-TWO", duration_slots=2)]))

    assert result.assignments[0].periods == [SlotPeriod.AM, SlotPeriod.PM]


def test_reports_resource_capacity_conflict_without_double_booking() -> None:
    only_am = [slot(1, SlotPeriod.AM)]
    inputs = planning_input(
        [task("SYN-TASK-001"), task("SYN-TASK-002")],
        crew_slots=only_am,
        bay_slots=only_am,
    )

    result = plan_schedule(inputs)

    assert len(result.assignments) == 1
    assert result.unassigned[0].task_id == "SYN-TASK-002"
    assert result.unassigned[0].reasons == [
        UnassignedReason.RESOURCE_CAPACITY_CONFLICT
    ]


def test_prerequisite_is_scheduled_on_a_strictly_earlier_day() -> None:
    inputs = planning_input(
        [
            task("SYN-TASK-DEPENDENT", prerequisites=["SYN-TASK-PREREQ"]),
            task("SYN-TASK-PREREQ"),
        ]
    )

    result = plan_schedule(inputs)
    by_id = {item.task_id: item for item in result.assignments}

    assert by_id["SYN-TASK-PREREQ"].day == 1
    assert by_id["SYN-TASK-DEPENDENT"].day == 2


def test_part_stock_is_consumed_once() -> None:
    inputs = planning_input(
        [
            task("SYN-TASK-001", part_id="SYN-PART-001"),
            task("SYN-TASK-002", part_id="SYN-PART-001"),
        ],
        parts=[{"part_id": "SYN-PART-001", "available_quantity": 1}],
    )

    result = plan_schedule(inputs)

    assert [item.task_id for item in result.assignments] == ["SYN-TASK-001"]
    assert result.unassigned[0].reasons == [UnassignedReason.PART_UNAVAILABLE]


def test_missing_due_inputs_are_not_guessed() -> None:
    inputs = planning_input(
        [task("SYN-TASK-001", due_at=None)],
        daily_usage=None,
    )

    result = plan_schedule(inputs)

    assert result.due_status_by_task["SYN-TASK-001"] == DueStatus.INPUT_REVIEW
    assert result.unassigned[0].reasons == [UnassignedReason.MISSING_DUE_DATA]


def test_due_status_uses_synthetic_utilization_projection() -> None:
    inputs = planning_input([task("SYN-TASK-001", due_at=135)])

    result = plan_schedule(inputs)

    assert result.due_status_by_task["SYN-TASK-001"] == DueStatus.DUE_WITHIN_HORIZON
    assert result.assignments[0].day == 1
    assert result.assignments[0].human_review_required is True


def test_task_with_latest_day_before_earliest_day_is_unassigned() -> None:
    inputs = planning_input([task("SYN-TASK-001", due_at=110, earliest_day=2)])

    result = plan_schedule(inputs)

    assert result.unassigned[0].reasons == [UnassignedReason.OUTSIDE_DUE_WINDOW]


def test_rejects_unknown_prerequisite_reference() -> None:
    with pytest.raises(ValidationError, match="unknown prerequisite IDs"):
        planning_input([task("SYN-TASK-001", prerequisites=["SYN-TASK-MISSING"])])


def test_rejects_cyclic_dependencies() -> None:
    with pytest.raises(ValidationError, match="must not contain a cycle"):
        planning_input(
            [
                task("SYN-TASK-001", prerequisites=["SYN-TASK-002"]),
                task("SYN-TASK-002", prerequisites=["SYN-TASK-001"]),
            ]
        )
