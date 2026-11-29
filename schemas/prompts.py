from __future__ import annotations

from math import ceil
from typing import Annotated, Literal

from pydantic import Field, model_validator

from schemas.scheduling import (
    DueStatus,
    ScheduleResult,
    StrictModel,
    SyntheticId,
    UnassignedReason,
)


EvidenceText = Annotated[str, Field(min_length=1, max_length=500)]
ExplanationText = Annotated[str, Field(min_length=1, max_length=2000)]
UniqueIdList = Annotated[list[SyntheticId], Field(max_length=100)]


class PlanningIntakeInput(StrictModel):
    case_id: SyntheticId
    notes: Annotated[str, Field(min_length=1, max_length=12000)]
    known_aircraft_ids: UniqueIdList = Field(default_factory=list)
    known_task_ids: UniqueIdList = Field(default_factory=list)
    known_resource_ids: UniqueIdList = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_known_ids(self) -> PlanningIntakeInput:
        for field_name in (
            "known_aircraft_ids",
            "known_task_ids",
            "known_resource_ids",
        ):
            values = getattr(self, field_name)
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must not contain duplicates")
        return self


class ExtractedFact(StrictModel):
    category: Literal[
        "aircraft_status", "task_reference", "constraint", "resource", "other"
    ]
    subject_id: SyntheticId | None = None
    value: EvidenceText
    source_quote: EvidenceText


class PlanningIntakeOutput(StrictModel):
    facts: list[ExtractedFact] = Field(max_length=100)
    unknowns: list[ExplanationText] = Field(max_length=50)
    conflicts: list[ExplanationText] = Field(max_length=50)
    human_review_required: Literal[True]

    @model_validator(mode="after")
    def validate_no_duplicate_facts(self) -> PlanningIntakeOutput:
        facts = [
            (fact.category, fact.subject_id, fact.value, fact.source_quote)
            for fact in self.facts
        ]
        if len(facts) != len(set(facts)):
            raise ValueError("facts must not contain duplicates")
        return self


class DueStatusExplainInput(StrictModel):
    case_id: SyntheticId
    aircraft_id: SyntheticId
    task_id: SyntheticId
    status: DueStatus
    current_utilization_hours: float = Field(ge=0, allow_inf_nan=False)
    due_at_utilization_hours: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )
    projected_daily_utilization_hours: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )

    @model_validator(mode="after")
    def validate_status_matches_supplied_values(self) -> DueStatusExplainInput:
        due_at = self.due_at_utilization_hours
        daily_usage = self.projected_daily_utilization_hours
        if due_at is None or daily_usage is None or daily_usage <= 0:
            expected = DueStatus.INPUT_REVIEW
        else:
            remaining = due_at - self.current_utilization_hours
            if remaining < 0:
                expected = DueStatus.PAST_DUE
            elif remaining == 0:
                expected = DueStatus.DUE_NOW
            elif ceil(remaining / daily_usage) <= 5:
                expected = DueStatus.DUE_WITHIN_HORIZON
            else:
                expected = DueStatus.NOT_DUE_WITHIN_HORIZON
        if self.status != expected:
            raise ValueError(
                f"status {self.status.value} does not match supplied values; "
                f"expected {expected.value}"
            )
        return self


class DueStatusExplainOutput(StrictModel):
    status: DueStatus
    explanation: ExplanationText
    cited_values: list[
        Literal[
            "current_utilization_hours",
            "due_at_utilization_hours",
            "projected_daily_utilization_hours",
        ]
    ] = Field(max_length=3)
    unknowns: list[ExplanationText] = Field(max_length=20)
    human_review_required: Literal[True]

    @model_validator(mode="after")
    def validate_unique_citations(self) -> DueStatusExplainOutput:
        if len(self.cited_values) != len(set(self.cited_values)):
            raise ValueError("cited_values must not contain duplicates")
        return self


class ScheduleReviewInput(StrictModel):
    case_id: SyntheticId
    schedule: ScheduleResult


class ScheduleTaskReview(StrictModel):
    task_id: SyntheticId
    classification: Literal[
        "candidate_assignment",
        "unassigned",
        "input_review",
        "human_attention",
    ]
    explanation: ExplanationText
    cited_scheduler_reasons: list[UnassignedReason] = Field(max_length=20)


class ScheduleReviewOutput(StrictModel):
    task_reviews: list[ScheduleTaskReview] = Field(max_length=200)
    open_questions: list[ExplanationText] = Field(max_length=50)
    scheduler_assignments_unchanged: Literal[True]
    human_review_required: Literal[True]

    @model_validator(mode="after")
    def validate_unique_reviewed_tasks(self) -> ScheduleReviewOutput:
        task_ids = [review.task_id for review in self.task_reviews]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("task_reviews must contain at most one entry per task")
        return self


class HandoverInput(StrictModel):
    case_id: SyntheticId
    schedule: ScheduleResult
    context: Annotated[str, Field(max_length=4000)] = ""


class HandoverBlocker(StrictModel):
    task_id: SyntheticId
    reasons: list[UnassignedReason] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_unique_reasons(self) -> HandoverBlocker:
        if len(self.reasons) != len(set(self.reasons)):
            raise ValueError("blocker reasons must not contain duplicates")
        return self


class HandoverOutput(StrictModel):
    summary: ExplanationText
    scheduled_task_ids: UniqueIdList
    unassigned_task_ids: UniqueIdList
    blockers: list[HandoverBlocker] = Field(max_length=200)
    open_questions: list[ExplanationText] = Field(max_length=50)
    human_review_required: Literal[True]

    @model_validator(mode="after")
    def validate_handover_ids_and_blockers(self) -> HandoverOutput:
        scheduled = set(self.scheduled_task_ids)
        unassigned = set(self.unassigned_task_ids)
        if scheduled & unassigned:
            raise ValueError("scheduled and unassigned task IDs must be disjoint")
        blocker_ids = [blocker.task_id for blocker in self.blockers]
        if len(blocker_ids) != len(set(blocker_ids)):
            raise ValueError("blockers must contain at most one entry per task")
        if set(blocker_ids) != unassigned:
            raise ValueError("each unassigned task must have exactly one blocker entry")
        return self


def validate_intake_against_input(
    result: PlanningIntakeOutput, source: PlanningIntakeInput
) -> None:
    for fact in result.facts:
        if fact.source_quote not in source.notes:
            raise ValueError(
                f"source quote is not present in the notes for fact {fact.value!r}"
            )
        if fact.subject_id is not None and fact.subject_id not in fact.source_quote:
            raise ValueError("fact subject_id must appear in its source quote")


def validate_due_explanation_against_input(
    result: DueStatusExplainOutput, source: DueStatusExplainInput
) -> None:
    if result.status != source.status:
        raise ValueError("explanation status must match the supplied status")
    available_values = {
        "current_utilization_hours",
        *(
            ["due_at_utilization_hours"]
            if source.due_at_utilization_hours is not None
            else []
        ),
        *(
            ["projected_daily_utilization_hours"]
            if source.projected_daily_utilization_hours is not None
            else []
        ),
    }
    if not set(result.cited_values) <= available_values:
        raise ValueError("cited_values must refer only to supplied values")


def validate_schedule_review_against_input(
    result: ScheduleReviewOutput, source: ScheduleReviewInput
) -> None:
    expected_ids = {
        assignment.task_id for assignment in source.schedule.assignments
    } | {item.task_id for item in source.schedule.unassigned}
    reviewed_ids = {item.task_id for item in result.task_reviews}
    if reviewed_ids != expected_ids:
        raise ValueError("task_reviews must cover exactly the scheduler task IDs")
    assigned_ids = {item.task_id for item in source.schedule.assignments}
    unassigned_by_id = {item.task_id: item for item in source.schedule.unassigned}
    for review in result.task_reviews:
        if review.task_id in assigned_ids:
            if review.cited_scheduler_reasons:
                raise ValueError("assigned-task reviews cannot cite unassigned reasons")
            continue
        expected_reasons = set(unassigned_by_id[review.task_id].reasons)
        if set(review.cited_scheduler_reasons) != expected_reasons:
            raise ValueError(
                "unassigned-task reviews must cite all and only scheduler reasons"
            )


def validate_handover_against_input(
    result: HandoverOutput, source: HandoverInput
) -> None:
    expected_scheduled = {
        assignment.task_id for assignment in source.schedule.assignments
    }
    expected_unassigned = {
        item.task_id for item in source.schedule.unassigned
    }
    if set(result.scheduled_task_ids) != expected_scheduled:
        raise ValueError("scheduled_task_ids must match the deterministic schedule")
    if set(result.unassigned_task_ids) != expected_unassigned:
        raise ValueError("unassigned_task_ids must match the deterministic schedule")
    expected_reasons = {
        item.task_id: {reason.value for reason in item.reasons}
        for item in source.schedule.unassigned
    }
    actual_reasons = {
        blocker.task_id: {reason.value for reason in blocker.reasons}
        for blocker in result.blockers
    }
    if actual_reasons != expected_reasons:
        raise ValueError("blockers must preserve scheduler unassigned reasons exactly")
