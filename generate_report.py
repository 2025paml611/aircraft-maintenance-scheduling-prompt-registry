from __future__ import annotations

import json
from collections import Counter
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


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    runs = manifest["runs"]
    completed = [run for run in runs if run["status"] == "COMPLETED"]
    not_run = [run for run in runs if run["status"] == "NOT_RUN"]
    full_set_runs = {}
    for run in completed:
        summary = run.get("summary")
        if summary and summary.get("case_count") == manifest["full_case_count"]:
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

    table_data = [["Model / run", "Status", "Case count", "First-pass", "Post-repair"]]
    for run in runs:
        summary = run.get("summary")
        if summary:
            table_data.append([
                run["model_id"],
                run["status"],
                str(summary["case_count"]),
                f"{summary['first_pass_schema_validity_percent']}%",
                f"{summary['post_repair_schema_validity_percent']}%",
            ])
        else:
            table_data.append([
                run["model_id"],
                run["status"],
                str(len(run.get("expected_case_ids", []))),
                "N/A",
                "N/A",
            ])
    table = Table(table_data, repeatRows=1, colWidths=[55 * mm, 22 * mm, 24 * mm, 27 * mm, 27 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183B56")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF4F7")]),
    ]))
    story += [Spacer(1, 8), table, PageBreak()]

    story += [
        Paragraph("Analyse", heading),
        Paragraph(
            "The current full-set runs cover Qwen3 4B, DeepSeek-R1-Distill-Qwen-7B, "
            "and gpt-oss-20b. All report 0% exact match, so none supports a production "
            "model recommendation. The local CPU results are exploratory and must be "
            "interpreted alongside latency and schema-validity metrics.",
            body,
        ),
        Paragraph(
            "For the matched schedule-review comparison, the dedicated v1 and v2 "
            "runs are recorded separately. v1 and v2 must be compared using identical "
            "case IDs, settings, and the same repaired-output policy.",
            body,
        ),
    ]

    for run in full_set_runs.values():
        summary = run["summary"]
        story.append(Paragraph(
            f"<b>{run['model_id']} full-set run:</b> "
            f"first-pass validity {summary['first_pass_schema_validity_percent']}%; "
            f"post-repair validity {summary['post_repair_schema_validity_percent']}%; "
            f"task quality {summary.get('task_quality_score_percent', 'N/A')}%; "
            f"exact match {summary['exact_match_percent']}%; "
            f"P50 {summary['p50_latency_ms']} ms; "
            f"P95 {summary['p95_latency_ms']} ms.",
            body,
        ))

    for run in completed:
        summary = run.get("summary")
        if not summary:
            continue
        story.append(Paragraph(
            f"<b>{run['model_id']}:</b> "
            f"{summary['case_count']} cases; "
            f"task-quality {summary.get('task_quality_score_percent', 'N/A')}%; "
            f"P50 {summary['p50_latency_ms']} ms; "
            f"P95 {summary['p95_latency_ms']} ms; "
            f"{summary['input_tokens']} input tokens; "
            f"{summary['output_tokens']} output tokens.",
            body,
        ))

    if not_run:
        story.append(Paragraph(
            "<b>Unavailable runs:</b> " +
            "; ".join(sorted({
                f"{run['model_id']} ({run['reason']})"
                for run in not_run
            })),
            body,
        ))

    categories = Counter()
    for run in completed:
        log = run.get("per_case_log")
        if not log:
            continue
        path = ROOT / log
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            row = json.loads(line)
            if row.get("inference_error"):
                categories["inference failure"] += 1
            elif not row.get("first_pass_valid"):
                error = str(row.get("first_error") or "")
                if "source quote" in error.lower() or "cited" in error.lower():
                    categories["unsupported or missing citation"] += 1
                elif "extra" in error.lower() or "json" in error.lower():
                    categories["schema / JSON break"] += 1
                elif "task" in error.lower() or "reason" in error.lower():
                    categories["task/reason mismatch"] += 1
                else:
                    categories["Pydantic or business-rule failure"] += 1
            if not row.get("post_repair_valid"):
                categories["repair failure"] += 1

    if categories:
        story.append(Paragraph("<b>Observed failure categories</b>", body))
        for category, count in categories.most_common():
            story.append(Paragraph(f"- {category}: {count}", small))

    story += [
        Paragraph(
            "<b>Migration decision:</b> do not migrate to Qwen3 4B or another "
            "unvalidated local model based on this evidence. Keep the deterministic "
            "scheduler as the only authoritative scheduling component.",
            body,
        ),
        Paragraph(
            "<b>Regression gates:</b> at least 95% post-repair schema validity; "
            "zero model outputs that alter scheduler assignments; no missed critical "
            "synthetic task/reason coverage; no more than a two-percentage-point "
            "macro-quality drop against the declared baseline; and P95 latency inside "
            "the prototype budget.",
            body,
        ),
        Paragraph(
            "<b>Release strategy:</b> shadow evaluate, require human review on every "
            "result, promote with a limited canary only after explicit authorization, "
            "and rollback immediately on schema/assignment violations or missed "
            "critical conflicts.",
            body,
        ),
        PageBreak(),
    ]

    story += [
        Paragraph("Reflect", heading),
        Paragraph(
            "The benchmark demonstrates that small local models can struggle to "
            "emit stable structured JSON and preserve exact task/reason coverage. "
            "Repair attempts improve visibility but do not prove task quality.",
            body,
        ),
        Paragraph(
            "The current evidence is limited to a local CPU runtime and a synthetic "
            "24-case benchmark. It does not measure real planner productivity, "
            "operational benefits, regulatory correctness, or organizational safety.",
            body,
        ),
        Paragraph(
            "All three models have matched schedule-review version comparisons "
            "recorded. Future work should complete held-out analysis, calibrate a "
            "human rubric on representative "
            "failures, and test prompt changes through immutable versions.",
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
