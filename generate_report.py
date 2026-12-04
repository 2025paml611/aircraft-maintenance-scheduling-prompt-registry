from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)


ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "eval" / "results" / "phase6_manifest.json"
OUTPUT = ROOT / "report.pdf"


def style(name: str, base: str, **kwargs: object) -> ParagraphStyle:
    return ParagraphStyle(name=name, parent=getSampleStyleSheet()[base], **kwargs)


def styled_table(
    data: list[list[str]],
    widths: list[float],
    font_size: float = 7.5,
) -> Table:
    table = Table(data, repeatRows=1, colWidths=widths)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183B56")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF4F7")]),
    ]))
    return table


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    runs = manifest["runs"]
    completed = [run for run in runs if run["status"] == "COMPLETED"]
    full_set_runs = {}
    for run in completed:
        summary = run.get("summary")
        if (
            summary
            and summary.get("case_count") == manifest["full_case_count"]
            and str(run.get("run_key", "")).startswith("full_registered_standalone_")
        ):
            full_set_runs[run["model_key"]] = run

    styles = getSampleStyleSheet()
    title_style = style(
        "TitleCenter",
        "Title",
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    heading = style("HeadingAnchor", "Heading1", textColor=colors.HexColor("#183B56"))
    body = style("Body", "BodyText", fontSize=9.5, leading=13)
    small = style("Small", "BodyText", fontSize=8, leading=10)

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Aircraft Maintenance Schedule Planning Assistant - Part B Report",
    )
    story = [
        Paragraph("Aircraft Maintenance Schedule Planning Assistant", title_style),
        Paragraph(
            "Versioned Prompt Registry and Schema-Validated Evaluation",
            style("Subtitle", "Title", fontSize=14, leading=17, alignment=TA_CENTER),
        ),
        Spacer(1, 8),
        Paragraph(
            "PCAM* ZG516 - Applied Generative AI, Assignment 2, Part B",
            style("Center", "BodyText", alignment=TA_CENTER),
        ),
        Spacer(1, 14),
    ]

    story += [
        Paragraph("Anchor", heading),
        Paragraph(
            "This project is an academic simulation of an aircraft-maintenance "
            "planning information workflow. The prototype uses fictional aircraft "
            "IDs, synthetic utilization values, student-authored tasks, resource "
            "availability, and explicit scheduling rules. It does not represent a "
            "deployed organizational process.",
            body,
        ),
        Paragraph(
            "A deterministic scheduler produces candidate slots, unassigned tasks, "
            "and machine-readable conflict reasons. Language-model prompts only "
            "normalize or explain supplied information. They cannot add, remove, "
            "transfer, or approve schedule assignments.",
            body,
        ),
        Paragraph(
            "<b>Safety and data boundary:</b> no real aircraft records, operational "
            "maintenance records, confidential manuals, personal data, credentials, "
            "or regulatory maintenance requirements are included. The synthetic rules "
            "must not assess airworthiness, authorize deferrals, make dispatch "
            "decisions, issue maintenance instructions, or approve return to service.",
            body,
        ),
        Paragraph(
            "The central [AI_ASSISTANT_USE.md](./AI_ASSISTANT_USE.md) records AI "
            "assistance. No AI system was used to invent ground-truth labels or "
            "model results.",
            body,
        ),
        PageBreak(),
    ]

    story += [
        Paragraph("Apply", heading),
        Paragraph(
            "The repository implements four prompts: planning intake, due-status "
            "explanation, schedule review, and planner handover. At least one "
            "prompt has a meaningful version pair: schedule-review v1.0.0 and "
            "v2.0.0 were designed and evaluated on the same case IDs.",
            body,
        ),
        Paragraph(
            "Prompt metadata and exact rendering are provided by a Python registry "
            "using immutable YAML definitions. Pydantic v2 input/output contracts "
            "cover enums, literals, nested models, field constraints, strict extra-field "
            "handling, and cross-field business validators.",
            body,
        ),
        Paragraph(
            "The tokenizer report counts 4,972 tokens across the five registered "
            "prompt entries and has 500-token-minimum coverage for each current "
            "prompt. Counts use the pinned Qwen/Qwen3-4B tokenizer.",
            body,
        ),
        Paragraph(
            "The golden set contains 24 original cases, including at least six edge "
            "or adversarial cases. It is split deterministically into development "
            "and held-out cases. The dataset statement explains provenance and "
            "handling.",
            body,
        ),
    ]

    model_order = [
        "qwen3-4b",
        "deepseek-r1-distill-qwen-7b",
        "gpt-oss-20b",
    ]
    model_names = {
        "qwen3-4b": "Qwen3 4B",
        "deepseek-r1-distill-qwen-7b": "DeepSeek-R1-Distill-Qwen-7B",
        "gpt-oss-20b": "gpt-oss-20b",
    }
    full_rows = {
        model_key: [
            json.loads(line)
            for line in (ROOT / str(full_set_runs[model_key]["per_case_log"]))
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        for model_key in model_order
    }
    for model_key, rows in full_rows.items():
        if len(rows) != manifest["full_case_count"]:
            raise ValueError(
                f"Expected {manifest['full_case_count']} full-set rows for {model_key}, "
                f"found {len(rows)}"
            )

    full_set_table = [[
        "Model",
        "First-pass",
        "Post-repair",
        "Task score*",
        "Exact",
        "P50/P95 (s)",
    ]]
    for model_key in model_order:
        summary = full_set_runs[model_key]["summary"]
        full_set_table.append([
            model_names[model_key],
            f"{summary['first_pass_schema_validity_percent']}%",
            f"{summary['post_repair_schema_validity_percent']}%",
            f"{summary['task_quality_score_percent']}%",
            f"{summary['exact_match_percent']}%",
            f"{summary['p50_latency_ms'] / 1000:.1f}/{summary['p95_latency_ms'] / 1000:.1f}",
        ])

    story += [
        Paragraph("Full-set model results", heading),
        styled_table(full_set_table, [43 * mm, 23 * mm, 23 * mm, 23 * mm, 18 * mm, 43 * mm]),
        Spacer(1, 5),
        Paragraph(
            "*Task score is a project-specific partial-field heuristic, not a "
            "human-validated semantic accuracy measure.",
            small,
        ),
        PageBreak(),
    ]

    all_full_rows = [
        row
        for model_key in model_order
        for row in full_rows[model_key]
    ]
    first_pass_valid_count = sum(row["first_pass_valid"] for row in all_full_rows)
    post_repair_valid_count = sum(row["post_repair_valid"] for row in all_full_rows)
    repair_rows = [row for row in all_full_rows if row["repair_attempted"]]
    repair_recoveries = sum(row["post_repair_valid"] for row in repair_rows)

    task_names = {
        "planning_intake": "Planning intake",
        "due_status_explain": "Due-status explanation",
        "schedule_review": "Schedule review",
        "planner_handover": "Planner handover",
    }
    task_score_table = [["Task-quality proxy (%)", "Qwen", "DeepSeek", "gpt-oss"]]
    for task, label in task_names.items():
        task_score_table.append([
            label,
            *[
                f"{sum(float(row['task_quality_score']) for row in full_rows[model_key] if row['prompt_task'] == task) / sum(row['prompt_task'] == task for row in full_rows[model_key]) * 100:.1f}"
                for model_key in model_order
            ],
        ])

    comparison_table = [["Model", "Post-repair v1/v2 (%)", "Quality v1/v2 (%)", "P50 v1/v2 (s)"]]
    comparisons = manifest["schedule_review_version_comparisons"]
    for model_key in model_order:
        comparison = comparisons[model_key]
        if comparison["status"] != "COMPLETED" or not comparison["same_cases"]:
            raise ValueError(f"Missing matched prompt-version comparison for {model_key}")
        v1 = comparison["prompt_v1"]
        v2 = comparison["prompt_v2"]
        comparison_table.append([
            model_names[model_key],
            f"{v1['post_repair_schema_validity_percent']:.1f}/{v2['post_repair_schema_validity_percent']:.1f}",
            f"{v1['task_quality_score_percent']:.1f}/{v2['task_quality_score_percent']:.1f}",
            f"{v1['p50_latency_ms'] / 1000:.1f}/{v2['p50_latency_ms'] / 1000:.1f}",
        ])

    story += [
        Paragraph("Analyse", heading),
        Paragraph(
            f"Across {len(all_full_rows)} full-set predictions, first-pass schema "
            f"validity was {first_pass_valid_count / len(all_full_rows) * 100:.1f}% "
            f"({first_pass_valid_count}/{len(all_full_rows)}); post-repair validity "
            f"was {post_repair_valid_count / len(all_full_rows) * 100:.1f}% "
            f"({post_repair_valid_count}/{len(all_full_rows)}). Exact match was "
            "0/72 for every model. There were "
            f"{len(repair_rows)} repair attempts, of which {repair_recoveries} "
            "produced schema-valid outputs.",
            body,
        ),
        Paragraph(
            "Per-task scores and matched schedule-review comparisons are below. "
            "The v2 rows for DeepSeek and gpt-oss were filtered from their full-set "
            "logs and matched to v1 on the same six case IDs.",
            body,
        ),
        styled_table(task_score_table, [58 * mm, 34 * mm, 43 * mm, 34 * mm], 7),
        Spacer(1, 5),
        styled_table(comparison_table, [43 * mm, 46 * mm, 43 * mm, 43 * mm], 7),
        Spacer(1, 5),
        Paragraph(
            "<b>Task-score limitation:</b> this project-specific metric is not "
            "human-validated. Intake scoring requires exact fact tuples, so concise "
            "paraphrases can score zero: DeepSeek shortened values in SYN-CASE-001 "
            "from '120 utilization hours' and 'due in 30 hours' to '120 hours' and "
            "'30 hours'. Other task scores omit some explanation, open-question, or "
            "handover-blocker fields, so a 100% proxy score is not semantic correctness. "
            "For example, gpt-oss omitted an expected open question for SYN-CASE-013 "
            "yet scored 100% on measured schedule-review fields. All models had zero "
            "exact matches.",
            body,
        ),
        Paragraph(
            "<b>Representative failures:</b> Qwen returned the input object rather "
            "than the required output contract for SYN-CASE-001 (planning intake) and "
            "SYN-CASE-013 (schedule review); its repairs did not fix those examples. "
            "DeepSeek's SYN-CASE-013 schedule-review output used "
            "'DUE_WITHIN_HORIZON' as a scheduler reason and uppercase "
            "'CANDIDATE_ASSIGNMENT', both outside the schema's allowed values. "
            "For due-status case SYN-CASE-009, it returned 'citation' instead of "
            "required 'cited_values'; repair also failed.",
            body,
        ),
        Paragraph(
            "Qwen's post-repair failures clustered in planning intake, schedule "
            "review, and handover (all six cases in each task); its due-status cases "
            "all passed after repair. DeepSeek repaired two of eight invalid first "
            "passes; its remaining invalid outputs were in due-status and schedule "
            "review. gpt-oss had no schema-invalid outputs or repairs, but exact "
            "match remained zero.",
            body,
        ),
        PageBreak(),
    ]

    story += [
        Paragraph("Reflect", heading),
        Paragraph(
            "<b>Recommendation:</b> select no model for authoritative or operational "
            "use. Keep the deterministic scheduler as the sole source of schedule "
            "assignments. gpt-oss is the strongest candidate for further offline, "
            "human-reviewed prototype testing based on schema validity and the "
            "task-score proxy, but its 0% exact match and the proxy's limitations "
            "preclude promotion.",
            body,
        ),
        Paragraph(
            "<b>Proposed regression gates:</b> on a frozen golden set plus a newly "
            "reviewed held-out set, require at least 95% post-repair schema validity, "
            "100% preservation of scheduler assignments and critical task/reason "
            "coverage, at least 90% on a human-calibrated task-quality rubric, and "
            "P95 latency no higher than 180 seconds per case on the reference CPU. "
            "No model was evaluated on this human-calibrated rubric; the current "
            "proxy cannot establish that gate or substitute for human review.",
            body,
        ),
        Paragraph(
            "<b>Shadow and rollback plan:</b> remain synthetic-data-only and shadow "
            "mode, with a human reviewing every output. Do not canary into a real "
            "maintenance workflow. Stop immediately on any changed assignment, "
            "missing critical task/reason, unsupported operational claim, or schema "
            "failure exposed to a reviewer; restore the deterministic-only workflow.",
            body,
        ),
        Paragraph(
            "<b>Limitations:</b> the evaluation covers 24 synthetic cases, including "
            "only six held-out cases, one selected full-set log per model, and a local "
            "CPU runtime; no systematic repeat-run study was performed. Exact match is "
            "string/structure equality and can penalize semantically equivalent "
            "wording, while the task-score proxy can miss semantic defects. No "
            "independent human quality review, real-world validation, hosted cost, or "
            "operational benefit was measured.",
            body,
        ),
        Paragraph(
            "All three models' matched prompt-version results remain imperfect; "
            "the version comparisons do not reverse the no-promotion decision. "
            "Future work should calibrate a human rubric, expand held-out cases, "
            "and repeat promising runs before revisiting selection.",
            body,
        ),
        Spacer(1, 12),
        Paragraph(
            "<b>Data-handling statement:</b> the repository contains only synthetic "
            "planning data and no operational aircraft information.",
            body,
        ),
        Paragraph(
            "<b>AI-assistant declaration:</b> GitHub Copilot using the Copilot SDK "
            "in VS Code assisted with boilerplate, implementation, tests, evaluation "
            "metrics, documentation, and report preparation. Ground truth and model "
            "results were not fabricated.",
            body,
        ),
    ]

    doc.build(story)
    print(f"Report written to {OUTPUT}")


if __name__ == "__main__":
    main()
