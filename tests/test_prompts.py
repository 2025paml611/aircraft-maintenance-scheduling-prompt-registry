from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from registry.registry import (
    ModelVariantNotFoundError,
    PromptDefinition,
    PromptNotFoundError,
    PromptRegistry,
    PromptVariableError,
)
from schemas.prompts import (
    DueStatusExplainInput,
    DueStatusExplainOutput,
    HandoverInput,
    HandoverOutput,
    PlanningIntakeInput,
    PlanningIntakeOutput,
    ScheduleReviewInput,
    ScheduleReviewOutput,
    ScheduleTaskReview,
    validate_due_explanation_against_input,
    validate_handover_against_input,
    validate_intake_against_input,
    validate_schedule_review_against_input,
)
from schemas.scheduling import (
    CandidateAssignment,
    DueStatus,
    ScheduleResult,
    SlotPeriod,
    UnassignedReason,
    UnassignedTask,
)


@pytest.fixture
def registry() -> PromptRegistry:
    return PromptRegistry()


def sample_schedule() -> ScheduleResult:
    return ScheduleResult(
        assignments=[
            CandidateAssignment(
                task_id="SYN-TASK-001",
                aircraft_id="SYN-AIR-001",
                day=1,
                periods=[SlotPeriod.AM],
                crew_id="SYN-CREW-001",
                bay_id="SYN-BAY-001",
                due_status=DueStatus.DUE_WITHIN_HORIZON,
            )
        ],
        unassigned=[
            UnassignedTask(
                task_id="SYN-TASK-002",
                due_status=DueStatus.INPUT_REVIEW,
                reasons=[UnassignedReason.MISSING_DUE_DATA],
            )
        ],
        due_status_by_task={
            "SYN-TASK-001": DueStatus.DUE_WITHIN_HORIZON,
            "SYN-TASK-002": DueStatus.INPUT_REVIEW,
        },
    )


def test_registry_lists_all_prompts_and_meaningful_version_pair(
    registry: PromptRegistry,
) -> None:
    assert registry.list_prompts() == [
        ("due_status_explain", "1.0.0"),
        ("planner_handover", "1.0.0"),
        ("planning_intake", "1.0.0"),
        ("schedule_review", "1.0.0"),
        ("schedule_review", "2.0.0"),
    ]
    assert (
        registry.get_prompt("schedule_review", "1.0.0").system_prompt
        != registry.get_prompt("schedule_review", "2.0.0").system_prompt
    )


def test_registry_returns_declared_schema(registry: PromptRegistry) -> None:
    assert (
        registry.get_schema("planning_intake", "1.0.0", "input")
        is PlanningIntakeInput
    )


def test_registry_resolves_every_declared_input_and_output_schema(
    registry: PromptRegistry,
) -> None:
    for prompt_id, version in registry.list_prompts():
        assert registry.get_schema(prompt_id, version, "input")
        assert registry.get_schema(prompt_id, version, "output")


def test_registry_renders_exact_prompt_and_variant(registry: PromptRegistry) -> None:
    rendered = registry.render_prompt(
        "planning_intake",
        "1.0.0",
        "qwen",
        {"input_json": '{"case_id":"SYN-CASE-001"}'},
    )

    assert "SYN-CASE-001" in rendered.user_prompt
    assert rendered.model_variant == "qwen"
    assert rendered.parameters.temperature == 0


def test_returned_prompt_metadata_cannot_mutate_registry_definition(
    registry: PromptRegistry,
) -> None:
    definition = registry.get_prompt("planning_intake", "1.0.0")
    definition.model_variants.clear()

    assert registry.get_prompt("planning_intake", "1.0.0").model_variants


@pytest.mark.parametrize(
    ("prompt_id", "version", "variant", "variables", "error"),
    [
        ("unknown", "1.0.0", "qwen", {"input_json": "{}"}, PromptNotFoundError),
        (
            "planning_intake",
            "9.9.9",
            "qwen",
            {"input_json": "{}"},
            PromptNotFoundError,
        ),
        (
            "planning_intake",
            "1.0.0",
            "unknown",
            {"input_json": "{}"},
            ModelVariantNotFoundError,
        ),
        (
            "planning_intake",
            "1.0.0",
            "qwen",
            {},
            PromptVariableError,
        ),
        (
            "planning_intake",
            "1.0.0",
            "qwen",
            {"input_json": "{}", "unexpected": "value"},
            PromptVariableError,
        ),
    ],
)
def test_registry_reports_unknown_or_invalid_request(
    registry: PromptRegistry,
    prompt_id: str,
    version: str,
    variant: str,
    variables: dict[str, str],
    error: type[Exception],
) -> None:
    with pytest.raises(error):
        registry.render_prompt(prompt_id, version, variant, variables)


def test_prompt_definition_rejects_undeclared_template_variables() -> None:
    with pytest.raises(ValidationError, match="template variables do not match"):
        PromptDefinition.model_validate(
            {
                "id": "test_prompt",
                "version": "1.0.0",
                "owner": "test",
                "description": "test",
                "task_type": "planning_intake",
                "input_schema": "PlanningIntakeInput",
                "output_schema": "PlanningIntakeOutput",
                "variables": {},
                "model_variants": {
                    "qwen": {
                        "model_family": "Qwen",
                        "response_mode": "json_object",
                        "reasoning_tag_policy": "none",
                        "notes": "test",
                    }
                },
                "default_params": {
                    "temperature": 0,
                    "top_p": 1,
                    "max_output_tokens": 10,
                },
                "changelog": ["test"],
                "created_at": date(2026, 11, 29),
                "system_prompt": "Hello {missing}",
                "user_template": "Input",
            }
        )


def test_due_status_input_rejects_mismatch_with_synthetic_rule() -> None:
    with pytest.raises(ValidationError, match="does not match supplied values"):
        DueStatusExplainInput(
            case_id="SYN-CASE-001",
            aircraft_id="SYN-AIR-001",
            task_id="SYN-TASK-001",
            status=DueStatus.PAST_DUE,
            current_utilization_hours=100,
            due_at_utilization_hours=110,
            projected_daily_utilization_hours=10,
        )


def test_due_status_input_accepts_input_review_for_missing_projection() -> None:
    result = DueStatusExplainInput(
        case_id="SYN-CASE-001",
        aircraft_id="SYN-AIR-001",
        task_id="SYN-TASK-001",
        status=DueStatus.INPUT_REVIEW,
        current_utilization_hours=100,
        due_at_utilization_hours=110,
        projected_daily_utilization_hours=None,
    )
    assert result.status == DueStatus.INPUT_REVIEW


def test_due_explanation_cannot_cite_missing_input_values() -> None:
    source = DueStatusExplainInput(
        case_id="SYN-CASE-001",
        aircraft_id="SYN-AIR-001",
        task_id="SYN-TASK-001",
        status=DueStatus.INPUT_REVIEW,
        current_utilization_hours=100,
        due_at_utilization_hours=110,
        projected_daily_utilization_hours=None,
    )
    result = DueStatusExplainOutput(
        status=DueStatus.INPUT_REVIEW,
        explanation="The synthetic status needs input review because no projection was supplied.",
        cited_values=[
            "current_utilization_hours",
            "due_at_utilization_hours",
            "projected_daily_utilization_hours",
        ],
        unknowns=["Projected daily utilization is missing."],
        human_review_required=True,
    )

    with pytest.raises(ValueError, match="refer only to supplied values"):
        validate_due_explanation_against_input(result, source)


def test_intake_quotes_must_be_present_in_source_notes() -> None:
    source = PlanningIntakeInput(
        case_id="SYN-CASE-001",
        notes="SYN-AIR-001 has 100 hours.",
        known_aircraft_ids=["SYN-AIR-001"],
    )
    result = PlanningIntakeOutput(
        facts=[
            {
                "category": "aircraft_status",
                "subject_id": "SYN-AIR-001",
                "value": "100 hours",
                "source_quote": "SYN-AIR-001 has 100 hours.",
            }
        ],
        unknowns=[],
        conflicts=[],
        human_review_required=True,
    )
    validate_intake_against_input(result, source)

    altered = result.model_copy(
        update={
            "facts": [
                result.facts[0].model_copy(update={"source_quote": "SYN-AIR-001 has 200 hours."})
            ]
        }
    )
    with pytest.raises(ValueError, match="source quote is not present"):
        validate_intake_against_input(altered, source)


def test_schedule_review_must_cover_each_scheduler_task_and_reason() -> None:
    source = ScheduleReviewInput(case_id="SYN-CASE-001", schedule=sample_schedule())
    result = ScheduleReviewOutput(
        task_reviews=[
            ScheduleTaskReview(
                task_id="SYN-TASK-001",
                classification="candidate_assignment",
                explanation="Candidate assignment is listed for human review.",
                cited_scheduler_reasons=[],
            ),
            ScheduleTaskReview(
                task_id="SYN-TASK-002",
                classification="input_review",
                explanation="The scheduler reported missing due data.",
                cited_scheduler_reasons=[UnassignedReason.MISSING_DUE_DATA],
            ),
        ],
        open_questions=[],
        human_review_required=True,
        scheduler_assignments_unchanged=True,
    )
    validate_schedule_review_against_input(result, source)

    omitted = result.model_copy(update={"task_reviews": result.task_reviews[:1]})
    with pytest.raises(ValueError, match="cover exactly"):
        validate_schedule_review_against_input(omitted, source)


def test_handover_must_preserve_exact_scheduler_ids_and_reasons() -> None:
    source = HandoverInput(case_id="SYN-CASE-001", schedule=sample_schedule())
    result = HandoverOutput(
        summary="Synthetic candidate assignments require human verification.",
        scheduled_task_ids=["SYN-TASK-001"],
        unassigned_task_ids=["SYN-TASK-002"],
        blockers=[
            {
                "task_id": "SYN-TASK-002",
                "reasons": ["MISSING_DUE_DATA"],
            }
        ],
        open_questions=[],
        human_review_required=True,
    )
    validate_handover_against_input(result, source)

    altered = result.model_copy(update={"scheduled_task_ids": ["SYN-TASK-002"]})
    with pytest.raises(ValueError, match="scheduled_task_ids must match"):
        validate_handover_against_input(altered, source)
