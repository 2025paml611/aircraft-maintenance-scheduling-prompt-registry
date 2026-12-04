# Aircraft Maintenance Schedule Planning Assistant

**PCAM* ZG516 - Applied Generative AI, Assignment 2, Part B (Individual)**

Versioned prompt registry and schema-validated evaluation for a **synthetic aircraft maintenance planning workflow**.

> **Prototype boundary:** This is an academic simulation. A deterministic program creates candidate schedule slots from synthetic task and resource constraints; language models help organize and explain supplied information. This project is not approved maintenance software and must not establish maintenance requirements, issue maintenance instructions, assess airworthiness, or approve dispatch or return to service. Any real-world plan requires qualified human review through approved processes.

## Status

**Phases 1–6 complete; Phase 7 pending.** The synthetic planning rules, deterministic candidate scheduler, Pydantic contracts, four prompt tasks, `schedule_review` v1/v2, Python registry API, tokenizer-count report, 24-case golden set, evaluation harness, and local run records are present. Full-set Qwen3 4B, DeepSeek-R1-Distill-Qwen-7B, and gpt-oss-20b runs and matched prompt-version comparisons for all three models are recorded.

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
|-- scheduler/
|   `-- planner.py
|-- registry/
|   |-- registry.py
|   |-- prompt_token_counts.json
|   `-- prompts/
|       |-- planning_intake.yaml
|       |-- due_status_explain.yaml
|       |-- schedule_review_v1.yaml
|       |-- schedule_review_v2.yaml
|       `-- planner_handover.yaml
|-- schemas/
|   |-- scheduling.py                # Synthetic scheduler contracts
|   `-- prompts.py                   # Prompt input/output contracts
|-- data/
|   |-- SYNTHETIC_PLANNING_SPEC.md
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
|-- requirements-dev.txt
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

## Technology stack and setup

The project uses Python 3.10+, Pydantic v2, PyYAML, and Hugging Face `tokenizers`. Pytest is used for development tests. Python 3.13.9 with Pydantic 2.12.4 and pytest 8.4.2 was used to verify the current implementation.

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python token_count.py
python data/generate_golden_set.py
python data/validate_golden_set.py
python eval/run_phase6.py
python generate_report.py
```

The token counter uses a pinned revision of the `Qwen/Qwen3-4B` tokenizer and records each prompt's system-plus-template token count in `registry/prompt_token_counts.json`. Template variables remain unexpanded in these reported counts. The command fails if any current prompt is below 500 tokens or their total is below 4,000.

The Phase 5 evaluation harness and Phase 6 model runner are implemented.
The runner reports task-quality scores, schema validity, exact match, repair
attempts, P50/P95 latency, token usage, and hosted cost.

## Phase 6 model evaluation

Run the registered prompts across the full golden set and compare both
`schedule_review` versions on the same six cases:

```powershell
python eval/run_phase6.py
```

The runner uses locally installed Ollama models only. It records model digests,
quantization, runtime and hardware metadata, generation settings, per-case logs,
and summaries under `eval/results/phase6_manifest.json`. Models not installed
locally and incomplete runs are marked `NOT_RUN`; results are never estimated.
Standalone runs made with `eval/evaluate.py` also write per-case logs and summaries
under `eval/results/`; completed full-set runs are recorded in the Phase 6 manifest.

**Recorded outcome:** Three local CPU full-set runs completed all 24 cases using
Ollama 0.40.19 and the same generation settings. Qwen3 4B (`Q4_K_M`) achieved
20.83% first-pass and 25% post-repair schema validity, 37.5% task quality, and
0% exact match (P50 49.9 s; P95 124.6 s). DeepSeek-R1-Distill-Qwen-7B
(`Q4_K_M`) achieved 66.67% first-pass and 75% post-repair schema validity,
68.06% task quality, and 0% exact match (P50 119.0 s; P95 262.0 s).
gpt-oss-20b (`MXFP4`) achieved 100% first-pass and post-repair schema validity,
87.5% task quality, and 0% exact match (P50 83.5 s; P95 156.4 s). In these
runs, gpt-oss had the highest validity and task-quality scores, while Qwen was
fastest; none achieved exact matches. The Qwen `schedule_review` v1/v2
comparison used the same six cases; post-repair validity was 33.33% for v1 and
0% for v2. The DeepSeek `schedule_review` v1/v2 comparison also used the same
six cases: v1 had 50% first-pass and post-repair validity, 88.89% task quality,
and 0% exact match; v2 had 0% first-pass validity, 33.33% post-repair validity,
83.33% task quality, and 0% exact match. The DeepSeek and gpt-oss v2 responses
were reused from their full-set runs and matched against v1 on the same six
cases. gpt-oss achieved 100% first-pass and post-repair validity and 100% task
quality for both versions, but 0% exact match for both; v1 P50/P95 latency was
74.9/129.3 s and v2 was 66.6/102.1 s. None of the three models achieved exact
matches in these prompt-version comparisons. These results do not support a
model recommendation; Phase 7 must analyze the failures.

## AI-use record

The project's AI-use declaration is maintained centrally in [AI_ASSISTANT_USE.md](./AI_ASSISTANT_USE.md).
