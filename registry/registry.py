from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from string import Formatter
from typing import Annotated, Literal, Mapping

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.prompts import (
    DueStatusExplainInput,
    DueStatusExplainOutput,
    HandoverInput,
    HandoverOutput,
    PlanningIntakeInput,
    PlanningIntakeOutput,
    ScheduleReviewInput,
    ScheduleReviewOutput,
)
from schemas.scheduling import PlanningInput, ScheduleResult


PromptId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
SemanticVersion = Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]


class PromptRegistryError(Exception):
    """Base error for prompt registry operations."""


class PromptNotFoundError(PromptRegistryError):
    pass


class ModelVariantNotFoundError(PromptRegistryError):
    pass


class PromptVariableError(PromptRegistryError):
    pass


class PromptVariable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["string"]
    description: Annotated[str, Field(min_length=1, max_length=300)]


class ModelVariant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_family: Literal["Qwen", "DeepSeek", "gpt-oss"]
    response_mode: Literal["json_object", "json_schema"]
    reasoning_tag_policy: Literal["none", "strip"]
    notes: Annotated[str, Field(min_length=1, max_length=500)]


class DefaultParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temperature: float = Field(ge=0, le=2)
    top_p: float = Field(gt=0, le=1)
    max_output_tokens: int = Field(ge=1, le=8192)


class PromptDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: PromptId
    version: SemanticVersion
    owner: Annotated[str, Field(min_length=1, max_length=100)]
    description: Annotated[str, Field(min_length=1, max_length=500)]
    task_type: Literal[
        "planning_intake",
        "due_status_explanation",
        "schedule_review",
        "planner_handover",
    ]
    input_schema: Annotated[str, Field(min_length=1, max_length=100)]
    output_schema: Annotated[str, Field(min_length=1, max_length=100)]
    variables: dict[str, PromptVariable]
    model_variants: dict[str, ModelVariant]
    default_params: DefaultParameters
    changelog: list[Annotated[str, Field(min_length=1, max_length=500)]]
    created_at: date
    system_prompt: Annotated[str, Field(min_length=1)]
    user_template: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def validate_template_variables(self) -> PromptDefinition:
        formatter = Formatter()
        placeholders: set[str] = set()
        for template in (self.system_prompt, self.user_template):
            try:
                for _, field_name, format_spec, conversion in formatter.parse(template):
                    if field_name is None:
                        continue
                    if not field_name.isidentifier() or format_spec or conversion:
                        raise ValueError(
                            "templates support only simple named variable placeholders"
                        )
                    placeholders.add(field_name)
            except ValueError as exc:
                raise ValueError(f"invalid prompt template: {exc}") from exc

        if placeholders != set(self.variables):
            missing = sorted(placeholders - self.variables.keys())
            unused = sorted(self.variables.keys() - placeholders)
            raise ValueError(
                f"template variables do not match declarations "
                f"(undeclared={missing}, unused={unused})"
            )
        if not self.model_variants:
            raise ValueError("at least one model variant is required")
        return self


@dataclass(frozen=True)
class RenderedPrompt:
    prompt_id: str
    version: str
    model_variant: str
    system_prompt: str
    user_prompt: str
    parameters: DefaultParameters
    variant_settings: ModelVariant


_SCHEMAS: dict[str, type[BaseModel]] = {
    model.__name__: model
    for model in (
        PlanningInput,
        ScheduleResult,
        PlanningIntakeInput,
        PlanningIntakeOutput,
        DueStatusExplainInput,
        DueStatusExplainOutput,
        ScheduleReviewInput,
        ScheduleReviewOutput,
        HandoverInput,
        HandoverOutput,
    )
}


class PromptRegistry:
    """Load immutable prompt ID/version definitions from YAML files."""

    def __init__(self, prompt_dir: Path | str | None = None) -> None:
        self.prompt_dir = (
            Path(prompt_dir) if prompt_dir is not None else Path(__file__).parent / "prompts"
        )
        if not self.prompt_dir.is_dir():
            raise FileNotFoundError(f"prompt directory does not exist: {self.prompt_dir}")

        definitions: dict[tuple[str, str], PromptDefinition] = {}
        for path in sorted((*self.prompt_dir.glob("*.yaml"), *self.prompt_dir.glob("*.yml"))):
            try:
                raw = yaml.safe_load(path.read_text(encoding="utf-8"))
                definition = PromptDefinition.model_validate(raw)
            except (yaml.YAMLError, ValueError) as exc:
                raise ValueError(f"invalid prompt definition in {path.name}: {exc}") from exc
            key = (definition.id, definition.version)
            if key in definitions:
                raise ValueError(
                    f"duplicate prompt definition {definition.id} v{definition.version}"
                )
            definitions[key] = definition

        self._definitions = definitions

    def list_prompts(self) -> list[tuple[str, str]]:
        return sorted(self._definitions)

    def get_prompt(self, prompt_id: str, version: str) -> PromptDefinition:
        try:
            return self._definitions[(prompt_id, version)].model_copy(deep=True)
        except KeyError as exc:
            raise PromptNotFoundError(
                f"unknown prompt ID/version: {prompt_id} v{version}"
            ) from exc

    def get_schema(self, prompt_id: str, version: str, role: Literal["input", "output"]) -> type[BaseModel]:
        if role not in ("input", "output"):
            raise ValueError(f"role must be 'input' or 'output', got {role!r}")
        definition = self.get_prompt(prompt_id, version)
        schema_name = (
            definition.input_schema if role == "input" else definition.output_schema
        )
        try:
            return _SCHEMAS[schema_name]
        except KeyError as exc:
            raise PromptRegistryError(
                f"unknown {role} schema {schema_name!r} in "
                f"{prompt_id} v{version}"
            ) from exc

    def render_prompt(
        self,
        prompt_id: str,
        version: str,
        model_variant: str,
        variables: Mapping[str, str],
    ) -> RenderedPrompt:
        definition = self.get_prompt(prompt_id, version)
        if model_variant not in definition.model_variants:
            choices = ", ".join(sorted(definition.model_variants))
            raise ModelVariantNotFoundError(
                f"unknown model variant {model_variant!r} for {prompt_id} "
                f"v{version}; available variants: {choices}"
            )

        supplied = set(variables)
        required = set(definition.variables)
        if supplied != required:
            missing = sorted(required - supplied)
            extra = sorted(supplied - required)
            raise PromptVariableError(
                f"prompt variables mismatch (missing={missing}, extra={extra})"
            )
        non_string = sorted(key for key, value in variables.items() if not isinstance(value, str))
        if non_string:
            raise PromptVariableError(
                f"prompt variables must be strings: {non_string}"
            )

        return RenderedPrompt(
            prompt_id=prompt_id,
            version=version,
            model_variant=model_variant,
            system_prompt=definition.system_prompt.format_map(variables),
            user_prompt=definition.user_template.format_map(variables),
            parameters=definition.default_params,
            variant_settings=definition.model_variants[model_variant],
        )
