# Part B Implementation Plan

## Project

**Aircraft Maintenance Schedule Planning Assistant — Versioned Prompt Registry**
PCAM* ZG516 · Applied Generative AI · Assignment 2, Part B (Individual)
**Status:** Phases 1–6 complete for locally available models; Phase 7
analysis and report are supported by generated repository evidence.

## 1. Use-case anchor

I am a software developer with experience in aircraft-maintenance software, working in an aerospace company's scheduled-maintenance context. Similar software-supported planning and report-generation activities are part of my organization's existing work environment. Internal maintenance engineers are the intended users; maintenance-related reports are reviewed through multiple internal meeting levels before relevant documentation proceeds through the established FAA-related certification process. This workplace context is based on my professional experience; specific system names, meeting titles, internal data, and approval criteria are omitted for confidentiality.

The Part B project is a separate academic prototype, not the organization's production application and not used in its approval process. It models selected aspects of the real maintenance-planning context using a fictional fleet, synthetic utilization data, a student-defined task list, and explicit resource constraints. Supporting on-time scheduled maintenance is the real-world business objective; this prototype's impact on on-time maintenance or review effort has not been measured.

The schedule itself is produced by deterministic code using the supplied synthetic constraints. The language model helps normalize planning inputs, explain due-status and scheduling results already calculated by the program, identify missing information or conflicts, and draft a planner handover. It cannot change assignments or establish maintenance requirements. The [use-case scenario](./use_case_scenario.md) describes the organizational context, proposed workflow, possible baseline measures, and boundaries in more detail.

The qualitative current-state baseline is the software-supported planning/report workflow and staged internal reviews described from my experience. No organization-specific preparation-time, rework, completeness, or on-time performance figures are included or claimed. The [use-case scenario](./use_case_scenario.md) separately labels fictional planning assumptions and proposes an authorized, human-reviewed measurement plan; neither those assumptions nor the synthetic benchmark establish actual organizational outcomes.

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
|   |-- scheduling.py
|   `-- prompts.py
|-- data/
|   |-- SYNTHETIC_PLANNING_SPEC.md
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
|-- requirements-dev.txt
|-- report.pdf
`-- AI_ASSISTANT_USE.md
```

## 11. Phase-wise implementation plan

The phases are ordered so that later work depends on reviewed outputs from earlier phases. Treat each phase as planned until its deliverables exist; do not report planned work as implemented or evaluated.

### Phase 1 — Confirm scope and define the synthetic planning problem

**Work**

- Confirm the classroom scenario and assignment requirements; ask the instructor if the simulated use case needs approval.
- Define the fictional fleet, synthetic task fields, planning horizon, resources, and explicit due-window and conflict rules.
- Record data provenance and review expectations before creating golden cases.

**Deliverables**

- Approved, bounded use-case description.
- Written synthetic data and scheduling-rule specification.
- Updated data-handling statement.

**Exit check:** The scenario uses no operational maintenance data and makes no unsupported deployment, safety, or benefit claims; every planned scheduling rule is explicit and testable in `data/SYNTHETIC_PLANNING_SPEC.md`.

### Phase 2 — Build and verify the deterministic scheduler

**Work**

- Implement candidate-slot generation from the synthetic inputs and stated constraints.
- Return unassigned tasks and machine-readable conflict reasons; do not allow model output to change assignments.
- Add focused tests for due windows, resource conflicts, dependencies, and invalid or missing inputs.

**Deliverables**

- Deterministic scheduler module.
- Scheduler tests and documented rule behavior.

**Exit check:** Tests demonstrate valid placement and rejection/reporting of infeasible tasks without relying on an LLM.

### Phase 3 — Define schemas, prompts, and registry

**Work**

- Define Pydantic v2 input and output contracts for each prompt, including constraints and a business-rule validator.
- Author four distinct prompts with required metadata and model variants.
- Create at least one meaningful, versioned prompt comparison (planned: `schedule_review` v1 and v2).
- Implement the Python registry API and test exact-version lookup, rendering, and clear errors for invalid requests.
- Measure each prompt with a target model tokenizer; revise useful content until each is at least 500 tokens and the total is at least 4,000, without filler.

**Deliverables**

- Schemas and schema tests.
- Versioned prompt YAML files and registry API.
- Recorded tokenizer counts and prompt changelog.

**Exit check:** Every prompt has a valid contract and complete metadata; registry tests pass; token thresholds are measured and met.

### Phase 4 — Create and validate the golden set

**Work**

- Create at least 20 original synthetic cases (target: 24), including at least four edge/adversarial cases (target: six).
- Include expected schema-valid outputs, category/difficulty tags, provenance/review notes, and scheduler results where relevant.
- Validate every record against its schema and review expected outputs against the written synthetic rules.
- If using a held-out split, record the deterministic split and keep held-out cases out of prompt tuning.

**Deliverables**

- `data/golden_set.jsonl` and a repeatable dataset validation check.
- Documented case provenance and any development/held-out split.

**Exit check:** The full set parses, meets minimum counts, and has checked expected outputs; no operational records or unverified model-generated labels are presented as ground truth.

### Phase 5 — Implement reproducible inference and evaluation

**Work**

- Implement the required model adapters and verify exact permitted checkpoints and runtime support.
- Add strict JSON parsing, Pydantic validation, business-rule checks, and a visible bounded repair attempt.
- Add a reproducible evaluation command, fixed run settings, per-case logs, task metrics, schema-validity metrics, latency percentiles, token usage, and applicable hosted cost.
- Test failure handling so invalid output and repair failures remain visible.
- Document dependency installation and tested commands in the README.

**Deliverables**

- Evaluation harness and focused tests.
- Reproducible command and per-case result format.
- Updated setup, technology-stack, and evaluation documentation.

**Exit check:** A clean, documented run reproduces results on the golden set and reports first-pass and post-repair validity separately.

### Phase 6 — Run model and prompt-version evaluations

**Work**

- Run the full golden set for each permitted Qwen, DeepSeek, and `gpt-oss-20b` model that is available.
- Compare `schedule_review` versions using identical cases and settings.
- Record exact model IDs, quantization, runtime/provider, hardware, context length, parameters, and run date.
- Mark unavailable or incomplete runs `NOT_RUN`; do not estimate results.

**Deliverables**

- Per-case logs and model/prompt summary results.
- Reproducible run metadata and version-comparison results.

**Exit check:** Every reported result is traceable to a completed run; incomplete runs are clearly excluded or marked `NOT_RUN`.

**Recorded outcome:** Standalone full-set runs for Qwen3 4B (`Q4_K_M`), DeepSeek-R1-Distill-Qwen-7B (`Q4_K_M`), and gpt-oss-20b (`MXFP4`) completed all 24 cases locally through Ollama 0.40.19 on CPU, using the same evaluation settings. Qwen recorded 20.83% first-pass validity, 25% post-repair validity, 37.5% task quality, 0% exact match, P50 49.9 s, and P95 124.6 s. DeepSeek recorded 66.67% first-pass validity, 75% post-repair validity, 68.06% task quality, 0% exact match, P50 119.0 s, and P95 262.0 s. gpt-oss recorded 100% first-pass and post-repair validity, 87.5% task quality, 0% exact match, P50 83.5 s, and P95 156.4 s. Matched six-case `schedule_review` v1/v2 comparisons are recorded for all three models; DeepSeek and gpt-oss v2 cases were reused from their full-set runs. For gpt-oss, both versions achieved 100% schema validity and task quality but 0% exact match. Logs, summaries, model/runtime metadata, and observations are in `eval/results/phase6_manifest.json` and the linked run artifacts.

### Phase 7 — Analyze results and complete the report

**Work**

- Analyze task quality, validity, latency, token usage, and applicable cost; annotate representative failures.
- Select a model per prompt or propose an evidence-backed migration with regression gates, shadow evaluation, and rollback conditions.
- Complete the report using Anchor / Apply / Analyse / Reflect, within the eight-page limit.
- Review data handling, safety boundaries, AI-use disclosure, README commands, and the final acceptance checklist.

**Deliverables**

- Final report and evidence-backed model recommendation or migration plan.
- Reviewed repository documentation and completed acceptance checklist.

**Exit check:** All claims are supported by recorded evidence, limitations are explicit, and the report and repository satisfy the assignment requirements.

**Recorded outcome:** Across 72 selected full-set predictions, first-pass schema validity was 62.5%, post-repair validity was 66.7%, and exact match was 0%. Of 27 repair attempts, three produced schema-valid outputs. Qwen's repeated input-shaped outputs and DeepSeek's confusion between status labels and scheduler reason codes are representative failures. gpt-oss had 100% full-set schema validity but 0% exact match. The original task-quality score is a partial-field heuristic and is not human-validated; evaluation now also records task-specific structured metrics for fact tuples, statuses/citations, task/reason coverage, and handover identifiers. No model is selected for authoritative use; the deterministic scheduler remains the source of truth, and gpt-oss is only a candidate for further offline, human-reviewed evaluation. The five-page `report.pdf` records the per-prompt/per-model results, failure analysis, limitations, and proposed gates and rollback plan.

## 12. Acceptance checklist

- [x] Four distinct versioned prompt tasks; each >=500 tokens and total >=4,000 measured tokens, with counts reported using a target tokenizer.
- [x] Complete prompt metadata and a Python registry API.
- [x] At least one prompt version pair evaluated on the same six cases.
- [x] Pydantic v2 input/output schemas for every prompt; enums/literals, nested models, constraints, and custom business validators.
- [x] At least 20 checked cases, including at least four edge/adversarial cases; ground-truth provenance explained.
- [x] Deterministic scheduler with tested due-window and resource constraints; its output is not controlled by the language model.
- [x] One-command reproducible evaluation and per-case logs.
- [x] Full-set evaluation on at least one allowed Qwen, one allowed DeepSeek, and `gpt-oss-20b` model; runtime details recorded.
- [x] First-pass and post-repair validity, exact-match quality, P50/P95 latency, token usage, and applicable local cost (none) recorded for the completed run.
- [x] Error analysis and evidence-based model selection or migration, including gates and rollback.
- [x] Report <=8 pages, required headings, data-handling statement, and centralized AI-use declaration.

**Current state:** Phases 1–7 are complete. Full-set runs, matched prompt-version comparisons, task-specific metrics, failure analysis, and the five-page report are recorded. No model is recommended for authoritative use; the deterministic scheduler remains authoritative.
