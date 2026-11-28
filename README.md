# Aircraft Maintenance Schedule Planning Assistant

**PCAM* ZG516 - Applied Generative AI, Assignment 2, Part B (Individual)**

Versioned prompt registry and schema-validated evaluation for a **synthetic aircraft maintenance planning workflow**.

> **Prototype boundary:** This is an academic simulation. A deterministic program creates candidate schedule slots from synthetic task and resource constraints; language models help organize and explain supplied information. This project is not approved maintenance software and must not establish maintenance requirements, issue maintenance instructions, assess airworthiness, or approve dispatch or return to service. Any real-world plan requires qualified human review through approved processes.

## Status

**Design and repository scaffold only.** The implementation plan and architecture are proposals. Prompt YAMLs, Pydantic schemas, synthetic planning rules and data, scheduler, golden set, inference adapters, evaluation code, model runs, and report have not yet been implemented. There are no benchmark results to reproduce at this stage.

The [use-case scenario](./use_case_scenario.md) is illustrative. It does not claim that this system or workflow is deployed at the student's organization, and no operational benefit has been measured.

## Architecture and plan

- [Implementation plan](./implementation_plan.md)
- [Scalable architecture diagram](./architecture.svg)
- [Use-case scenario](./use_case_scenario.md)

## Planned repository structure

```text
.
|-- README.md
|-- implementation_plan.md
|-- architecture.svg
|-- registry/
|   |-- registry.py
|   `-- prompts/
|       |-- planning_intake.yaml
|       |-- due_status_explain.yaml
|       |-- schedule_review.yaml
|       `-- planner_handover.yaml
|-- schemas/
|   `-- *.py                         # Pydantic v2 input/output contracts
|-- data/
|   |-- golden_set.jsonl             # >=20 synthetic cases; >=4 edge/adversarial
|   `-- DATA_STATEMENT.md
|-- eval/
|   |-- evaluate.py
|   |-- metrics.py
|   `-- results/                     # per-case logs and model summaries
|-- models/
|   `-- config.yaml                  # allowed model IDs and runtime settings
|-- tests/
|-- token_count.py
|-- requirements.txt
|-- report.pdf                       # final Part B report, <=8 pages
`-- AI_ASSISTANT_USE.md
```

Empty scaffold directories are shown as planned locations; Git will track them once they contain project files.

## Scope and data handling

The planned simulation uses fictional aircraft IDs, utilization values, maintenance tasks, due windows, and resource availability. A deterministic scheduler checks the stated project rules and produces candidate slots, unassigned tasks, and conflict reasons. The language model may normalize inputs, explain computed results, identify missing information, and draft a handover; it must not alter or approve the schedule.

Use synthetic or properly anonymized data only. Do not commit personal information, real aircraft identifiers, confidential maintenance records, restricted manuals, API keys, or credentials. [data/DATA_STATEMENT.md](./data/DATA_STATEMENT.md) records that no operational data is present yet; update it with actual provenance and handling before adding a dataset. Ground truth and synthetic rules must be reviewed by the student, and any AI assistance must be disclosed accurately in the central declaration.

## Assignment requirements to satisfy

- At least four distinct, versioned prompts with the required metadata and a Python registry API.
- At least 4,000 prompt tokens in total, with no prompt below 500 tokens; report counts by prompt using at least one target model's tokenizer. Do not pad prompts with filler.
- Pydantic v2 input and output contracts for every prompt, with enums/literals, nested models, field constraints, and at least one business-rule validator.
- At least one prompt with two or more versions, evaluated on the same cases.
- At least 20 ground-truth cases, each with a schema-valid expected output and category/difficulty tag; at least four must be edge or adversarial cases.
- A deterministic schedule generator with tested due-window and resource constraints, separate from model-generated text.
- One reproducible evaluation command with fixed settings; report first-pass and post-repair schema validity separately and log per-case results.
- Evaluate at least three permitted open-weight model families: Qwen, DeepSeek, and OpenAI gpt-oss-20b. Record model ID, quantization, runtime/provider, hardware, and parameters. Do not report unrun models.
- Compare task-appropriate quality, schema validity, P50/P95 latency, token usage, and hosted cost where applicable; analyze errors.
- Make an evidence-backed migration plan or per-prompt model selection, with regression gates and rollback/canary strategy.
- Submit the Part B report in the required Anchor / Apply / Analyse / Reflect structure, no more than eight pages, with a data-handling statement and AI-assistant declaration.

## Setup and evaluation

No executable setup or evaluation command is available yet because the code and dependencies have not been implemented. Once available, the README must provide dependency installation and one command that reproduces evaluation, for example:

```powershell
python eval/evaluate.py --model <allowed-model-id> --prompt-version <semver>
```

The final README must document how to run all three model families across the full golden set, as well as deterministic settings and output locations. Until then, model evaluation and all performance claims are **NOT RUN**.

## AI-use record

The project's AI-use declaration is maintained centrally in [AI_ASSISTANT_USE.md](./AI_ASSISTANT_USE.md).
