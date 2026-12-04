# Aircraft Maintenance Schedule Planning Assistant

**PCAM* ZG516 - Applied Generative AI, Assignment 2, Part B (Individual)**

Versioned prompt registry and schema-validated evaluation for a **synthetic aircraft maintenance planning workflow**.

> **Prototype boundary:** This is an academic simulation. A deterministic program creates candidate schedule slots from synthetic task and resource constraints; language models help organize and explain supplied information. This project is not approved maintenance software and must not establish maintenance requirements, issue maintenance instructions, assess airworthiness, or approve dispatch or return to service. Any real-world plan requires qualified human review through approved processes.

## Status

**Phases 1–7 complete.** The synthetic planning rules, deterministic candidate scheduler, Pydantic contracts, four prompt tasks, `schedule_review` v1/v2, Python registry API, tokenizer-count report, 24-case golden set, evaluation harness, three-model evaluation, error analysis, and report are complete.

The [use-case scenario](./use_case_scenario.md) is illustrative. It does not claim that this system or workflow is deployed at the student's organization, and no operational benefit has been measured.

## Architecture and plan

- [Implementation plan](./implementation_plan.md)
- [Scalable architecture diagram](./architecture.svg)
- [Use-case scenario](./use_case_scenario.md)

## Project structure

```text
.
|-- data/             # Synthetic planning rules, golden cases, and data statement
|-- eval/             # Evaluation CLI, metrics, runner, and results
|-- models/           # Allowed model IDs and local Ollama names
|-- registry/         # Versioned YAML prompts and Python registry API
|-- scheduler/        # Deterministic candidate scheduler
|-- schemas/          # Pydantic input/output contracts
|-- tests/            # Automated project tests
|-- generate_report.py
|-- implementation_plan.md
|-- report.pdf
|-- requirements*.txt
|-- token_count.py
`-- README.md
```

## Scope and data handling

This project simulates a workflow using fictional aircraft IDs, utilization values, maintenance tasks, due windows, and resource availability. A deterministic scheduler checks the stated project rules and produces candidate slots, unassigned tasks, and conflict reasons. The language model may normalize inputs, explain computed results, identify missing information, and draft a handover; it must not alter or approve the schedule.

Use synthetic or properly anonymized data only. Do not commit personal information, real aircraft identifiers, confidential maintenance records, restricted manuals, API keys, or credentials. [data/DATA_STATEMENT.md](./data/DATA_STATEMENT.md) records that no operational data is present yet; update it with actual provenance and handling before adding a dataset. Ground truth and synthetic rules must be reviewed by the student, and any AI assistance must be disclosed accurately in the central declaration.

## Quick start

This is a Python command-line project, not a web or desktop application. Python
3.10 or newer is required; Python 3.13.9 was used for the recorded test run.

### 1. Create the Python environment

From the repository root, create and activate a virtual environment, then
install the development dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

On macOS or Linux, activate it with:

```sh
source .venv/bin/activate
```

### 2. Run tests and validate the checked-in cases

These commands do not call a model or require Ollama:

```powershell
python -m pytest -q
python data/validate_golden_set.py
```

To see all evaluator options:

```powershell
python eval/evaluate.py --help
```

### 3. Set up local model inference (optional)

Model inference uses [Ollama](https://ollama.com/) by default in the examples
below. Install and start Ollama, then pull the models you intend to run. Pulling
all three is required for a complete Phase 6 run; a single model is enough for
an individual evaluation.

```powershell
ollama --version
ollama pull qwen3:4b
ollama pull deepseek-r1:7b
ollama pull gpt-oss:20b
ollama list
```

The project’s model keys map to these local Ollama names in
`models/config.yaml`. Models can require substantial memory and disk space;
inference time depends on the model and hardware. Tests and golden-set
validation can be run without downloading models.

### 4. Run one evaluation

This evaluates the six `schedule_review` cases with Qwen3 4B and writes a
per-case JSONL log and summary JSON under `eval/results/`:

```powershell
python eval/evaluate.py --model qwen3-4b --adapter ollama --prompt-task schedule_review --prompt-version 1.0.0
```

Use the full Phase 6 runner below to evaluate all registered prompts and
compare the schedule-review versions across the configured models.

## Assignment requirements implemented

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

## Additional reproducibility commands

The project uses Pydantic v2, PyYAML, Hugging Face `tokenizers`, and pytest.
Python 3.13.9 with Pydantic 2.12.4 and pytest 8.4.2 was used to verify the
current implementation. The following commands are available from the
repository root:

```powershell
python token_count.py
python data/validate_golden_set.py
python eval/run_phase6.py
python generate_report.py
```

The checked-in golden set can be rebuilt intentionally with:

```powershell
python data/generate_golden_set.py
python data/validate_golden_set.py
```

Regeneration overwrites `data/golden_set.jsonl`; it is not needed for normal
setup or evaluation.

The token counter uses a pinned revision of the `Qwen/Qwen3-4B` tokenizer and records each prompt's system-plus-template token count in `registry/prompt_token_counts.json`. Template variables remain unexpanded in these reported counts. The command fails if any current prompt is below 500 tokens or their total is below 4,000.

`eval/evaluate.py` runs an individual model evaluation; `eval/run_phase6.py`
orchestrates the full benchmark. Results include task-quality scores, schema
validity, exact match, repair attempts, latency, token usage, and applicable
hosted cost.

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

### Run an individual prompt/version comparison

Use the model key, task, and version to run one prompt configuration at a time.
The following commands rerun `schedule_review` v1 and v2 separately for each
model; each run evaluates the six registered schedule-review cases and writes
its own JSONL log and summary under `eval/results/`.

```powershell
python eval/evaluate.py --model qwen3-4b --adapter ollama --prompt-task schedule_review --prompt-version 1.0.0
python eval/evaluate.py --model qwen3-4b --adapter ollama --prompt-task schedule_review --prompt-version 2.0.0

python eval/evaluate.py --model deepseek-r1-distill-qwen-7b --adapter ollama --prompt-task schedule_review --prompt-version 1.0.0
python eval/evaluate.py --model deepseek-r1-distill-qwen-7b --adapter ollama --prompt-task schedule_review --prompt-version 2.0.0

python eval/evaluate.py --model gpt-oss-20b --adapter ollama --prompt-task schedule_review --prompt-version 1.0.0
python eval/evaluate.py --model gpt-oss-20b --adapter ollama --prompt-task schedule_review --prompt-version 2.0.0
```

For a different task, replace `schedule_review` with `planning_intake`,
`due_status_explain`, or `planner_handover`; use a version registered for that
task. See all supported options with `python eval/evaluate.py --help`.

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
matches in these prompt-version comparisons.

## Phase 7 analysis and conclusion

Across the 72 selected full-set predictions, first-pass schema validity was
62.5%, post-repair validity was 66.7%, and exact match was 0%. Of 27 repair
attempts, three produced valid outputs. Qwen frequently returned input-shaped
objects, DeepSeek confused status labels with scheduler reason codes, and
gpt-oss had no schema failures but still missed exact ground truth.

The task-quality score is a partial-field heuristic, not a human-validated
semantic measure: it can penalize concise paraphrases and can give full credit
when explanation or open-question details differ. No model is selected for
authoritative use. The deterministic scheduler remains the source of truth;
gpt-oss is only a candidate for further offline, human-reviewed evaluation.
The [five-page report](./report.pdf) adds per-prompt/per-model results and
task-specific structured metrics, plus representative failures, limitations,
and proposed regression and rollback gates. Structured scores are computed from
fact tuples, status/citation fields, task and reason coverage, and handover IDs;
they do not judge prose semantics.

## AI-use record

The project's AI-use declaration is maintained centrally in [AI_ASSISTANT_USE.md](./AI_ASSISTANT_USE.md).
