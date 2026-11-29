from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


HORIZON_DAYS = 5
SyntheticId = Annotated[str, Field(pattern=r"^SYN-[A-Z0-9][A-Z0-9-]*$", min_length=6, max_length=40)]
Label = Annotated[str, Field(min_length=1, max_length=40)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SlotPeriod(str, Enum):
    AM = "AM"
    PM = "PM"


class DueStatus(str, Enum):
    PAST_DUE = "PAST_DUE"
    DUE_NOW = "DUE_NOW"
    DUE_WITHIN_HORIZON = "DUE_WITHIN_HORIZON"
    NOT_DUE_WITHIN_HORIZON = "NOT_DUE_WITHIN_HORIZON"
    INPUT_REVIEW = "INPUT_REVIEW"


class UnassignedReason(str, Enum):
    MISSING_DUE_DATA = "MISSING_DUE_DATA"
    OUTSIDE_DUE_WINDOW = "OUTSIDE_DUE_WINDOW"
    DEPENDENCY_UNASSIGNED = "DEPENDENCY_UNASSIGNED"
    DEPENDENCY_TIMING_CONFLICT = "DEPENDENCY_TIMING_CONFLICT"
    PART_UNAVAILABLE = "PART_UNAVAILABLE"
    NO_QUALIFIED_CREW = "NO_QUALIFIED_CREW"
    NO_COMPATIBLE_BAY = "NO_COMPATIBLE_BAY"
    NO_AVAILABLE_RESOURCE_SLOT = "NO_AVAILABLE_RESOURCE_SLOT"
    RESOURCE_CAPACITY_CONFLICT = "RESOURCE_CAPACITY_CONFLICT"


class WorkSlot(StrictModel):
    day: int = Field(ge=1, le=HORIZON_DAYS)
    period: SlotPeriod


class AircraftInput(StrictModel):
    aircraft_id: SyntheticId
    current_utilization_hours: float = Field(ge=0, allow_inf_nan=False)
    projected_daily_utilization_hours: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )


class PartRequirement(StrictModel):
    part_id: SyntheticId
    quantity: int = Field(ge=1)


class TaskInput(StrictModel):
    task_id: SyntheticId
    aircraft_id: SyntheticId
    due_at_utilization_hours: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )
    earliest_day: int = Field(ge=1, le=HORIZON_DAYS)
    duration_slots: Literal[1, 2]
    required_skill: Label
    required_bay_type: Label
    required_parts: list[PartRequirement] = Field(default_factory=list)
    prerequisite_task_ids: list[SyntheticId] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_references(self) -> TaskInput:
        part_ids = [part.part_id for part in self.required_parts]
        if len(part_ids) != len(set(part_ids)):
            raise ValueError("required_parts must not contain duplicate part IDs")
        prerequisite_ids = self.prerequisite_task_ids
        if len(prerequisite_ids) != len(set(prerequisite_ids)):
            raise ValueError("prerequisite_task_ids must not contain duplicates")
        if self.task_id in prerequisite_ids:
            raise ValueError("a task cannot depend on itself")
        return self


class CrewInput(StrictModel):
    crew_id: SyntheticId
    skill: Label
    available_slots: list[WorkSlot]

    @model_validator(mode="after")
    def validate_unique_slots(self) -> CrewInput:
        keys = [(slot.day, slot.period) for slot in self.available_slots]
        if len(keys) != len(set(keys)):
            raise ValueError("available_slots must not contain duplicates")
        return self


class BayInput(StrictModel):
    bay_id: SyntheticId
    bay_type: Label
    available_slots: list[WorkSlot]

    @model_validator(mode="after")
    def validate_unique_slots(self) -> BayInput:
        keys = [(slot.day, slot.period) for slot in self.available_slots]
        if len(keys) != len(set(keys)):
            raise ValueError("available_slots must not contain duplicates")
        return self


class PartStock(StrictModel):
    part_id: SyntheticId
    available_quantity: int = Field(ge=0)


class PlanningInput(StrictModel):
    aircraft: list[AircraftInput]
    tasks: list[TaskInput]
    crew: list[CrewInput]
    bays: list[BayInput]
    parts: list[PartStock]

    @model_validator(mode="after")
    def validate_references_and_dependencies(self) -> PlanningInput:
        aircraft_by_id = {item.aircraft_id: item for item in self.aircraft}
        tasks_by_id = {item.task_id: item for item in self.tasks}
        part_ids = {item.part_id for item in self.parts}

        if len(aircraft_by_id) != len(self.aircraft):
            raise ValueError("aircraft IDs must be unique")
        if len(tasks_by_id) != len(self.tasks):
            raise ValueError("task IDs must be unique")
        if len({item.crew_id for item in self.crew}) != len(self.crew):
            raise ValueError("crew IDs must be unique")
        if len({item.bay_id for item in self.bays}) != len(self.bays):
            raise ValueError("bay IDs must be unique")
        if len(part_ids) != len(self.parts):
            raise ValueError("part IDs must be unique")

        for task in self.tasks:
            if task.aircraft_id not in aircraft_by_id:
                raise ValueError(f"unknown aircraft ID for task {task.task_id}")
            unknown_parts = {
                part.part_id for part in task.required_parts if part.part_id not in part_ids
            }
            if unknown_parts:
                raise ValueError(
                    f"unknown part IDs for task {task.task_id}: {sorted(unknown_parts)}"
                )
            unknown_tasks = set(task.prerequisite_task_ids) - tasks_by_id.keys()
            if unknown_tasks:
                raise ValueError(
                    f"unknown prerequisite IDs for task {task.task_id}: "
                    f"{sorted(unknown_tasks)}"
                )

        state: dict[str, int] = {}

        def visit(task_id: str) -> None:
            task_state = state.get(task_id, 0)
            if task_state == 1:
                raise ValueError("task prerequisites must not contain a cycle")
            if task_state == 2:
                return
            state[task_id] = 1
            for prerequisite_id in tasks_by_id[task_id].prerequisite_task_ids:
                visit(prerequisite_id)
            state[task_id] = 2

        for task_id in tasks_by_id:
            visit(task_id)

        return self


class CandidateAssignment(StrictModel):
    task_id: SyntheticId
    aircraft_id: SyntheticId
    day: int = Field(ge=1, le=HORIZON_DAYS)
    periods: list[SlotPeriod] = Field(min_length=1, max_length=2)
    crew_id: SyntheticId
    bay_id: SyntheticId
    due_status: DueStatus
    human_review_required: Literal[True] = True


class UnassignedTask(StrictModel):
    task_id: SyntheticId
    due_status: DueStatus
    reasons: list[UnassignedReason] = Field(min_length=1)


class ScheduleResult(StrictModel):
    assignments: list[CandidateAssignment]
    unassigned: list[UnassignedTask]
    due_status_by_task: dict[SyntheticId, DueStatus]
