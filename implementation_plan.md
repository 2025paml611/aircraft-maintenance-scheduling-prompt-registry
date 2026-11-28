# Part B Implementation Plan

## Project

**Aircraft Maintenance Schedule Planning Assistant — Versioned Prompt Registry**
PCAM* ZG516 · Applied Generative AI · Assignment 2, Part B (Individual)
**Status:** Design and repository scaffold; implementation and evaluation are pending.

## 1. Use-case anchor

I work in the Aerospace domain. For this assignment, I will build a simulated planning-support prototype around a fictional aircraft fleet. It will use synthetic utilization data, a student-defined maintenance task list, and explicit resource constraints to demonstrate how upcoming work could be organized into candidate schedule slots.

The schedule itself will be produced by deterministic code using the supplied synthetic constraints. The language model will help normalize planning inputs, explain due-status and scheduling results already calculated by the program, identify missing information or conflicts, and draft a planner handover. It will not calculate or approve airworthiness or maintenance requirements. The [use-case scenario](./use_case_scenario.md) gives the concise scenario and its boundaries.

This is a classroom simulation, not a claim about a process or deployment at my organization. I will not claim an organizational metric or benefit without evidence. If a simulated scenario is not sufficiently connected to my work, I will confirm acceptability with the instructor before building further.

### Safety and data boundary

The prototype will use synthetic aircraft IDs, utilization values, tasks, due windows, and resource availability. Its task intervals and rules are examples created for this exercise, not approved maintenance-program data, regulatory guidance, or maintenance instructions. The prototype will not assess airworthiness, authorize deferrals, make dispatch decisions, or approve return to service. Any real-world plan requires verification by appropriately qualified personnel under approved processes.

I will not include personal data, real aircraft identifiers, confidential maintenance records, restricted manuals, credentials, or secrets. Any AI assistance used in preparing project materials or data will be described accurately in the central `AI_ASSISTANT_USE.md`.

## 2. Simulated planning workflow

The prototype will accept synthetic fleet status, task requirements, and a planning horizon. A deterministic scheduler will check stated due windows and resource constraints and produce candidate work slots plus explicit unassigned tasks and conflict reasons. A model must not silently change the scheduler's output.

I will implement four separate prompts, each with its own schema, version history, model settings, and evaluation metric:

| Prompt ID | Role | Expected structured result |
|---|---|---|
| `planning_intake` | Normalize planner notes and synthetic fleet/task inputs without adding facts. | Structured aircraft status, task references, stated constraints, and unknowns. |
| `due_status_explain` | Explain a due status already calculated by deterministic code. | Concise explanation tied to supplied values and rule IDs; no recalculation. |
| `schedule_review` | Describe candidate-slot conflicts, missing inputs, and unassigned tasks from scheduler output. | Conflict list, missing information, affected task IDs, and human-review flag. |
| `planner_handover` | Summarize the proposed schedule for a planning handover. | Upcoming slots, deferred/unassigned tasks, blockers, and open questions. |

These are distinct information tasks; the language model is not the scheduling engine. Each prompt must contain at least 500 measured tokens, and the four prompts must total at least 4,000 tokens. I will report per-prompt counts using a target model tokenizer and will not pad prompts with filler. Useful prompt content will include task-specific instructions, synthetic vocabulary and rules, examples, abstention behavior, and output contracts.

I will version at least one prompt through two evaluated versions (planned: `schedule_review` v1 and v2). The comparison will use the same cases and model settings, with a changelog explaining the changes.

## 3. Deterministic scheduler and registry design

The scheduler will be deliberately small and reproducible. It will operate only on synthetic data and explicit project rules, such as task due windows, estimated duration, required skill or bay, available planning slots, task dependencies, and synthetic parts availability. It will return a candidate schedule, unassigned tasks, and machine-readable reasons. It will not infer missing constraints or represent its output as an approved maintenance schedule.

Prompt bodies will live in YAML files under `registry/prompts/`; evaluation code will retrieve them through a Python API rather than hard-code them. Each prompt entry will include:

- `id`, semantic `version`, `owner`, `description`, and `task_type`;
- input and output schema identifiers;
- a typed-variable template;
- `model_variants` and `default_params` (including temperature and output-token limit);
- `changelog` and `created_at`.

The registry API will support listing prompts and retrieving/rendering an exact prompt ID, version, and model variant. It will fail clearly for unknown IDs or versions, absent template variables, invalid metadata, and unsupported model variants. Published versions will be immutable; prompt, schema, rule, or example changes will create a new version.

Model-specific variants will capture portability differences such as chat formatting, JSON mode, reasoning-tag handling, and supported decoding settings. Business rules and task intent will remain consistent across model families.

## 4. Pydantic contracts and validation

I will use Pydantic v2 input and output models for every prompt. The schema set will demonstrate enums or literals, nested models, constrained fields (length, range, and pattern constraints where appropriate), and at least one custom `model_validator` encoding a rule from the synthetic scheduling policy.

Planned invariants include:

- aircraft, task, resource, slot, and rule identifiers must refer to the supplied synthetic planning data;
- the model cannot create, remove, or reassign a scheduler-produced slot;
- schedule feasibility, due-window arithmetic, and resource conflicts are checked by deterministic code, not accepted from model prose;
- missing or conflicting inputs remain explicit rather than being guessed;
- every model-generated review or handover keeps human verification mandatory;
- unknown task requirements must not be presented as approved maintenance requirements.

The output pipeline will parse strict JSON, validate the Pydantic model, then run business-rule checks against the scheduler output. I will record first-pass validity separately from any bounded repair attempt and post-repair validity. Repair failures will remain visible; they will not be converted to silent success.

## 5. Golden set

I will create `data/golden_set.jsonl` with 24 cases as a target (the assignment minimum is 20). At least six cases will be edge or adversarial cases, including conflicting utilization values, missing due-window data, resource contention, incompatible skills or bays, unavailable synthetic parts, task dependencies, long input, and embedded prompt injection.

Each case will include the prompt task, synthetic input, deterministic scheduler result where relevant, expected schema-valid output, category/difficulty tag, and provenance/review note. I will create original cases and check expected outputs against the written synthetic rules. I will not use another group's set or present model-generated labels as verified operational ground truth. The report will explain the limits of this simulated benchmark.

If I split cases into development and held-out sets, I will record the deterministic split and keep held-out cases out of prompt tuning. I will not report development results as held-out results.

## 6. Models and reproducibility

I will evaluate at least three permitted open-weight model families, subject to runtime and hardware availability:

1. Qwen (candidate: Qwen3-4B);
2. DeepSeek (candidate: DeepSeek-R1-Distill-Qwen-7B);
3. OpenAI `gpt-oss-20b`.

Before evaluation, I will verify the exact checkpoint and that it meets the assignment's allowed-family rule. For every run, I will record model ID, quantization, runtime/provider, hardware, context length, decoding parameters, and date. I will not claim a model was evaluated unless the full golden set ran on it. If a model cannot be run, I will report `NOT_RUN`, not estimate its result.

The evaluation command will accept a model and exact prompt version, for example:

```powershell
python eval/evaluate.py --model <allowed-model-id> --prompt-version <semver>
```

I will document a second command or supported option to run the full golden set across all three model families. Runs will use fixed case order/seed where relevant and temperature 0 or the closest supported deterministic setting. The harness will log per-case results as CSV or JSON. If an LLM-as-judge is added, it will use an allowed model and be calibrated against at least five human-scored cases.

## 7. Evaluation plan

I will report task-appropriate quality for each prompt and model. I will measure schema validity on the first attempt and after repair separately, along with P50/P95 latency over the full case set, input/output token usage, and hosted cost where applicable. Deterministic scheduler correctness will be tested separately from model output quality.

| Prompt/component | Primary metric | Additional checks |
|---|---|---|
| `planning_intake` | Field-level exact match / F1. | Unsupported-fact count; required-field coverage. |
| `due_status_explain` | Agreement with expected explanation rubric. | Correct use of supplied status; no recalculated or invented values. |
| `schedule_review` | Conflict and missing-input precision/recall. | No altered slot assignments; human-review invariant. |
| `planner_handover` | Defined human rubric for completeness and consistency. | Correct task/slot references; unresolved items retained. |
| Deterministic scheduler | Expected-slot and constraint-check accuracy. | No resource overlap, invalid task placement, or silent task omission. |

Per-case logs will support error analysis. I will annotate two or three representative failures, using categories such as schema break, unsupported task/slot, missed conflict, invented value, reasoning-tag leakage, refusal, or injection success. I will compare the two prompt versions on the same cases and settings.

I will not invent operational baseline timings, model scores, token counts, or cost savings. If I cannot measure an organizational baseline, I will state that limitation and keep claims limited to the synthetic benchmark.

## 8. Model selection or migration

After all three model runs, I will either recommend a model for each prompt or propose a migration from a named baseline to a candidate. The recommendation will be based on measured quality, schema validity, latency, context limits, runtime constraints, licensing, and cost where applicable. Scheduler correctness will be reported independently; model performance cannot compensate for a violated scheduling constraint.

I will define release gates before interpreting results and justify them in the report. Candidate gates include:

- at least 95% schema validity after the single bounded repair attempt;
- zero cases where model output changes a deterministic task-slot assignment;
- no missed critical synthetic conflicts in the scheduler or review output;
- no more than a two-percentage-point macro-F1 drop against the declared baseline;
- P95 latency within a stated prototype budget.

I will define a shadow evaluation and rollback condition. A canary would require actual organizational authorization; this classroom prototype will not be connected to live maintenance operations.

## 9. Part B report

I will prepare a report of no more than eight pages using the required **Anchor, Apply, Analyse, Reflect** headings:

- **Anchor:** domain context, simulated planning problem, workflow, and data handling.
- **Apply:** registry architecture, prompt inventory and tokenizer counts, version diff, schemas, deterministic scheduler, and business validators.
- **Analyse:** golden-set provenance, exact model/runtime setup, per-prompt/per-model results, scheduler tests, version comparison, annotated failures, and model selection or migration.
- **Reflect:** limitations, what failed or surprised me, synthetic-data limits, governance/monitoring needs, and next steps.

The AI-assistant use declaration will be maintained centrally in `AI_ASSISTANT_USE.md`; I will avoid duplicating its detailed disclosure in every project file. I will keep the declaration accurate and follow the instructor's guidance.

## 10. Repository layout

All Part B files will remain in this folder. The scaffold follows the assignment deliverables; planned directories will be tracked once implementation files are added.

```text
.
|-- README.md
|-- implementation_plan.md
|-- architecture.svg
|-- use_case_scenario.md
|-- registry/
|   |-- registry.py
|   `-- prompts/
|       |-- planning_intake.yaml
|       |-- due_status_explain.yaml
|       |-- schedule_review.yaml
|       `-- planner_handover.yaml
|-- schemas/
|   `-- *.py
|-- data/
|   |-- golden_set.jsonl
|   `-- DATA_STATEMENT.md
|-- eval/
|   |-- evaluate.py
|   |-- metrics.py
|   `-- results/
|-- models/
|   `-- config.yaml
|-- tests/
|-- token_count.py
|-- requirements.txt
|-- report.pdf
`-- AI_ASSISTANT_USE.md
```

## 11. Implementation sequence

1. Confirm the academic scenario and describe it without unsupported claims about my organization.
2. Define the synthetic fleet, task list, due-window rules, planning slots, resources, and conflict conditions.
3. Specify the deterministic scheduling algorithm and test its constraints independently of any model.
4. Define input/output contracts, then author four distinct prompts, model variants, metadata, a meaningful version pair, and tokenizer counts.
5. Author and schema-check the golden set, including edge/adversarial cases and provenance notes.
6. Implement the registry API, model adapters, JSON/Pydantic/business-rule validation, and visible bounded repair.
7. Add reproducible evaluation, per-case logs, metrics, and tests; verify the README's one-command reproduction.
8. Run the full golden set on each permitted model family and compare prompt versions.
9. Analyze errors, select a model or propose a gated migration, and complete the report and data-handling review.

## 12. Acceptance checklist

- [ ] Four distinct versioned prompt artifacts; each >=500 tokens and total >=4,000 measured tokens, with counts reported.
- [ ] Complete prompt metadata and a Python registry API.
- [ ] At least one prompt version pair actually evaluated on the same cases.
- [ ] Pydantic v2 input/output schemas for every prompt; enums/literals, nested models, constraints, and a custom business validator.
- [ ] At least 20 checked cases, including at least four edge/adversarial cases; ground-truth provenance explained.
- [ ] Deterministic scheduler with tested due-window and resource constraints; its output is not controlled by the language model.
- [ ] One-command reproducible evaluation and per-case logs.
- [ ] Full-set evaluation on at least one allowed Qwen, one allowed DeepSeek, and `gpt-oss-20b` model; runtime details recorded.
- [ ] First-pass and post-repair validity, task metrics, P50/P95 latency, token usage, and applicable cost reported.
- [ ] Error analysis and evidence-based model selection or migration, including gates and rollback.
- [ ] Report <=8 pages, required headings, data-handling statement, and centralized AI-use declaration.

**Current state:** proposal and scaffold only. Prompts, schemas, synthetic task data, scheduler, golden cases, evaluation code, model runs, results, and report are not yet implemented.
