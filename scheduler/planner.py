from __future__ import annotations

from math import ceil

from schemas.scheduling import (
    HORIZON_DAYS,
    AircraftInput,
    CandidateAssignment,
    DueStatus,
    PlanningInput,
    ScheduleResult,
    SlotPeriod,
    TaskInput,
    UnassignedReason,
    UnassignedTask,
)


_PERIODS = (SlotPeriod.AM, SlotPeriod.PM)


def _due_status(task: TaskInput, aircraft: AircraftInput) -> tuple[DueStatus, int | None]:
    due_at = task.due_at_utilization_hours
    daily_usage = aircraft.projected_daily_utilization_hours
    if due_at is None or daily_usage is None or daily_usage <= 0:
        return DueStatus.INPUT_REVIEW, None

    remaining = due_at - aircraft.current_utilization_hours
    if remaining < 0:
        return DueStatus.PAST_DUE, 1
    if remaining == 0:
        return DueStatus.DUE_NOW, 1

    days_to_due = ceil(remaining / daily_usage)
    if days_to_due <= HORIZON_DAYS:
        return DueStatus.DUE_WITHIN_HORIZON, days_to_due
    return DueStatus.NOT_DUE_WITHIN_HORIZON, HORIZON_DAYS


def _task_priority(
    task: TaskInput, aircraft_by_id: dict[str, AircraftInput]
) -> tuple[int, str]:
    _, latest_day = _due_status(task, aircraft_by_id[task.aircraft_id])
    return (latest_day if latest_day is not None else HORIZON_DAYS + 1, task.task_id)


def _required_periods(duration_slots: int) -> tuple[tuple[SlotPeriod, ...], ...]:
    if duration_slots == 1:
        return ((SlotPeriod.AM,), (SlotPeriod.PM,))
    return ((SlotPeriod.AM, SlotPeriod.PM),)


def plan_schedule(planning_input: PlanningInput) -> ScheduleResult:
    """Create deterministic candidate slots from validated synthetic inputs."""
    aircraft_by_id = {item.aircraft_id: item for item in planning_input.aircraft}
    task_by_id = {item.task_id: item for item in planning_input.tasks}

    due_status_by_task: dict[str, DueStatus] = {}
    latest_day_by_task: dict[str, int | None] = {}
    for task in planning_input.tasks:
        status, latest_day = _due_status(task, aircraft_by_id[task.aircraft_id])
        due_status_by_task[task.task_id] = status
        latest_day_by_task[task.task_id] = latest_day

    remaining_parts = {
        stock.part_id: stock.available_quantity for stock in planning_input.parts
    }
    crew_calendar = {
        item.crew_id: {(slot.day, slot.period) for slot in item.available_slots}
        for item in planning_input.crew
    }
    bay_calendar = {
        item.bay_id: {(slot.day, slot.period) for slot in item.available_slots}
        for item in planning_input.bays
    }
    occupied_crew: set[tuple[str, int, SlotPeriod]] = set()
    occupied_bays: set[tuple[str, int, SlotPeriod]] = set()
    assignments_by_task: dict[str, CandidateAssignment] = {}
    assignments: list[CandidateAssignment] = []
    unassigned: list[UnassignedTask] = []

    pending = set(task_by_id)
    processed: set[str] = set()
    while pending:
        ready = [
            task_by_id[task_id]
            for task_id in pending
            if set(task_by_id[task_id].prerequisite_task_ids) <= processed
        ]
        task = min(ready, key=lambda item: _task_priority(item, aircraft_by_id))
        pending.remove(task.task_id)
        processed.add(task.task_id)

        status = due_status_by_task[task.task_id]
        latest_day = latest_day_by_task[task.task_id]
        if latest_day is None:
            unassigned.append(
                UnassignedTask(
                    task_id=task.task_id,
                    due_status=status,
                    reasons=[UnassignedReason.MISSING_DUE_DATA],
                )
            )
            continue

        latest_day = min(latest_day, HORIZON_DAYS)
        if any(
            prerequisite_id not in assignments_by_task
            for prerequisite_id in task.prerequisite_task_ids
        ):
            unassigned.append(
                UnassignedTask(
                    task_id=task.task_id,
                    due_status=status,
                    reasons=[UnassignedReason.DEPENDENCY_UNASSIGNED],
                )
            )
            continue

        earliest_day = task.earliest_day
        if task.prerequisite_task_ids:
            earliest_day = max(
                earliest_day,
                max(
                    assignments_by_task[item].day
                    for item in task.prerequisite_task_ids
                )
                + 1,
            )
            if earliest_day > latest_day:
                unassigned.append(
                    UnassignedTask(
                        task_id=task.task_id,
                        due_status=status,
                        reasons=[UnassignedReason.DEPENDENCY_TIMING_CONFLICT],
                    )
                )
                continue
        elif earliest_day > latest_day:
            unassigned.append(
                UnassignedTask(
                    task_id=task.task_id,
                    due_status=status,
                    reasons=[UnassignedReason.OUTSIDE_DUE_WINDOW],
                )
            )
            continue

        if any(
            remaining_parts[part.part_id] < part.quantity
            for part in task.required_parts
        ):
            unassigned.append(
                UnassignedTask(
                    task_id=task.task_id,
                    due_status=status,
                    reasons=[UnassignedReason.PART_UNAVAILABLE],
                )
            )
            continue

        eligible_crew = sorted(
            (item for item in planning_input.crew if item.skill == task.required_skill),
            key=lambda item: item.crew_id,
        )
        eligible_bays = sorted(
            (item for item in planning_input.bays if item.bay_type == task.required_bay_type),
            key=lambda item: item.bay_id,
        )
        if not eligible_crew or not eligible_bays:
            reasons = []
            if not eligible_crew:
                reasons.append(UnassignedReason.NO_QUALIFIED_CREW)
            if not eligible_bays:
                reasons.append(UnassignedReason.NO_COMPATIBLE_BAY)
            unassigned.append(
                UnassignedTask(task_id=task.task_id, due_status=status, reasons=reasons)
            )
            continue

        assignment: CandidateAssignment | None = None
        has_calendar_candidate = False
        has_capacity_conflict = False
        for day in range(earliest_day, latest_day + 1):
            for periods in _required_periods(task.duration_slots):
                slot_keys = [(day, period) for period in periods]
                for crew in eligible_crew:
                    if not all(key in crew_calendar[crew.crew_id] for key in slot_keys):
                        continue
                    for bay in eligible_bays:
                        if not all(key in bay_calendar[bay.bay_id] for key in slot_keys):
                            continue
                        has_calendar_candidate = True
                        if any(
                            (crew.crew_id, slot_day, period) in occupied_crew
                            or (bay.bay_id, slot_day, period) in occupied_bays
                            for slot_day, period in slot_keys
                        ):
                            has_capacity_conflict = True
                            continue

                        assignment = CandidateAssignment(
                            task_id=task.task_id,
                            aircraft_id=task.aircraft_id,
                            day=day,
                            periods=list(periods),
                            crew_id=crew.crew_id,
                            bay_id=bay.bay_id,
                            due_status=status,
                        )
                        break
                    if assignment is not None:
                        break
                if assignment is not None:
                    break
            if assignment is not None:
                break

        if assignment is None:
            reason = (
                UnassignedReason.RESOURCE_CAPACITY_CONFLICT
                if has_capacity_conflict
                else UnassignedReason.NO_AVAILABLE_RESOURCE_SLOT
            )
            unassigned.append(
                UnassignedTask(
                    task_id=task.task_id,
                    due_status=status,
                    reasons=[reason],
                )
            )
            continue

        assignments.append(assignment)
        assignments_by_task[task.task_id] = assignment
        for period in assignment.periods:
            occupied_crew.add((assignment.crew_id, assignment.day, period))
            occupied_bays.add((assignment.bay_id, assignment.day, period))
        for part in task.required_parts:
            remaining_parts[part.part_id] -= part.quantity

    return ScheduleResult(
        assignments=assignments,
        unassigned=unassigned,
        due_status_by_task=due_status_by_task,
    )
