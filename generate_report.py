from __future__ import annotations

from collections import Counter
from html import escape
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from eval.metrics import percentile, task_metrics
from registry.registry import PromptRegistry


ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "eval" / "results" / "phase6_manifest.json"
TOKEN_COUNTS = ROOT / "registry" / "prompt_token_counts.json"
GOLDEN_SET = ROOT / "data" / "golden_set.jsonl"
OUTPUT = ROOT / "report.pdf"

MODEL_ORDER = [
    "qwen3-4b",
    "deepseek-r1-distill-qwen-7b",
    "gpt-oss-20b",
]
MODEL_NAMES = {
    "qwen3-4b": "Qwen3 4B",
    "deepseek-r1-distill-qwen-7b": "DeepSeek-R1-Distill-Qwen-7B",
    "gpt-oss-20b": "gpt-oss-20b",
}
TASK_ORDER = [
    "planning_intake",
    "due_status_explain",
    "schedule_review",
    "planner_handover",
]
TASK_NAMES = {
    "planning_intake": "Planning intake",
    "due_status_explain": "Due-status explanation",
    "schedule_review": "Schedule review",
    "planner_handover": "Planner handover",
}
TASK_ROLES = {
    "planning_intake": "Evidence-grounded extraction",
    "due_status_explanation": "Explain computed due status",
    "schedule_review": "Review scheduler results",
    "planner_handover": "Draft human-review handover",
}


def style(name: str, base: str, **kwargs: object) -> ParagraphStyle:
    return ParagraphStyle(name=name, parent=getSampleStyleSheet()[base], **kwargs)


def styled_table(
    data: list[list[object]],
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
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF4F7")]),
    ]))
    return table


def paragraph_table(
    data: list[list[str]],
    widths: list[float],
    font_size: float = 6.5,
) -> Table:
    header_style = ParagraphStyle(
        "TableHeader",
        parent=getSampleStyleSheet()["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=font_size,
        leading=font_size + 1,
        textColor=colors.white,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=getSampleStyleSheet()["BodyText"],
        fontSize=font_size,
        leading=font_size + 1,
    )
    cells = [
        [
            Paragraph(
                escape(value).replace("\n", "<br/>"),
                header_style if row_index == 0 else cell_style,
            )
            for value in row
        ]
        for row_index, row in enumerate(data)
    ]
    return styled_table(cells, widths, font_size)


class PromptWorkflowDiagram(Flowable):
    def __init__(self) -> None:
        super().__init__()
        self.width = 178 * mm
        self.height = 94

    def draw(self) -> None:
        canvas = self.canv
        box_width = 145
        box_height = 36
        gap = (self.width - 3 * box_width) / 2
        x_positions = [0, box_width + gap, 2 * (box_width + gap)]
        top_y = 55
        bottom_y = 5

        def draw_box(x: float, y: float, lines: tuple[str, ...], fill: str) -> None:
            canvas.setFillColor(colors.HexColor(fill))
            canvas.setStrokeColor(colors.HexColor("#64748B"))
            canvas.roundRect(x, y, box_width, box_height, 5, fill=1, stroke=1)
            canvas.setFillColor(colors.HexColor("#0F172A"))
            canvas.setFont("Helvetica-Bold", 6.5)
            for index, line in enumerate(lines):
                canvas.drawCentredString(
                    x + box_width / 2,
                    y + box_height / 2 + (3 - index * 9),
                    line,
                )

        def draw_arrow(x1: float, y1: float, x2: float, y2: float) -> None:
            canvas.setStrokeColor(colors.HexColor("#334155"))
            canvas.setFillColor(colors.HexColor("#334155"))
            canvas.setLineWidth(1)
            canvas.line(x1, y1, x2, y2)
            if x2 > x1:
                points = [x2, y2, x2 - 5, y2 + 3, x2 - 5, y2 - 3]
            elif x2 < x1:
                points = [x2, y2, x2 + 5, y2 + 3, x2 + 5, y2 - 3]
            else:
                points = [x2, y2, x2 - 3, y2 + 5, x2 + 3, y2 + 5]
            path = canvas.beginPath()
            path.moveTo(points[0], points[1])
            path.lineTo(points[2], points[3])
            path.lineTo(points[4], points[5])
            path.close()
            canvas.drawPath(path, fill=1, stroke=0)

        top_nodes = [
            (("Synthetic case", "+ deterministic scheduler"), "#EFF6FF"),
            (("Pydantic", "input validation"), "#F5F3FF"),
            (("YAML registry", "select one of 4 task prompts"), "#ECFEFF"),
        ]
        bottom_nodes = [
            (("Per-case logs + metrics", "human review required"), "#F0FDF4"),
            (("Pydantic output check", "cross-check; one repair"), "#FFF7ED"),
            (("Model adapter", "Qwen / DeepSeek / gpt-oss"), "#ECFEFF"),
        ]
        for x, (lines, fill) in zip(x_positions, top_nodes):
            draw_box(x, top_y, lines, fill)
        for x, (lines, fill) in zip(x_positions, bottom_nodes):
            draw_box(x, bottom_y, lines, fill)

        top_center = top_y + box_height / 2
        bottom_center = bottom_y + box_height / 2
        draw_arrow(
            x_positions[0] + box_width + 3,
            top_center,
            x_positions[1] - 3,
            top_center,
        )
        draw_arrow(
            x_positions[1] + box_width + 3,
            top_center,
            x_positions[2] - 3,
            top_center,
        )
        draw_arrow(
            x_positions[2] + box_width / 2,
            top_y - 2,
            x_positions[2] + box_width / 2,
            bottom_y + box_height + 2,
        )
        draw_arrow(
            x_positions[2] - 3,
            bottom_center,
            x_positions[1] + box_width + 3,
            bottom_center,
        )
        draw_arrow(
            x_positions[1] - 3,
            bottom_center,
            x_positions[0] + box_width + 3,
            bottom_center,
        )


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    completed = [run for run in manifest["runs"] if run["status"] == "COMPLETED"]
    full_set_runs = {
        run["model_key"]: run
        for run in completed
        if run.get("summary", {}).get("case_count") == manifest["full_case_count"]
        and str(run.get("run_key", "")).startswith("full_registered_standalone_")
    }
    missing_models = [model for model in MODEL_ORDER if model not in full_set_runs]
    if missing_models:
        raise ValueError(f"Missing completed full-set runs for: {missing_models}")

    full_rows = {
        model_key: read_jsonl(ROOT / str(full_set_runs[model_key]["per_case_log"]))
        for model_key in MODEL_ORDER
    }
    for model_key, rows in full_rows.items():
        if len(rows) != manifest["full_case_count"]:
            raise ValueError(
                f"Expected {manifest['full_case_count']} full-set rows for "
                f"{model_key}, found {len(rows)}"
            )

    token_data = json.loads(TOKEN_COUNTS.read_text(encoding="utf-8"))
    token_lookup = {
        (entry["prompt_id"], entry["version"]): entry["tokens"]
        for entry in token_data["all_prompt_versions"]
    }
    registry = PromptRegistry()
    all_prompt_versions = token_data["all_prompt_versions"]
    current_prompts = token_data["current_prompts"]
    all_prompt_total = sum(entry["tokens"] for entry in all_prompt_versions)
    current_prompt_total = token_data["current_prompt_total_tokens"]

    title_style = style(
        "TitleCenter",
        "Title",
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    heading = style("ReportHeading", "Heading1", textColor=colors.HexColor("#183B56"))
    subheading = style("ReportSubheading", "Heading2", textColor=colors.HexColor("#183B56"))
    body = style("ReportBody", "BodyText", fontSize=8.6, leading=11.2, spaceAfter=5)
    small = style("ReportSmall", "BodyText", fontSize=7.2, leading=9)

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=13 * mm,
        bottomMargin=13 * mm,
        title="Aircraft Maintenance Schedule Planning Assistant - Part B Report",
    )
    story = [
        Paragraph("Aircraft Maintenance Schedule Planning Assistant", title_style),
        Paragraph(
            "Versioned Prompt Registry and Schema-Validated Evaluation",
            style("Subtitle", "Title", fontSize=13, leading=16, alignment=TA_CENTER),
        ),
        Spacer(1, 5),
        Paragraph(
            "PCAM* ZG516 - Applied Generative AI, Assignment 2, Part B",
            style("ReportCenter", "BodyText", alignment=TA_CENTER, fontSize=8.5),
        ),
        Spacer(1, 8),
        Paragraph("Anchor", heading),
        Paragraph(
            "<b>Workplace context:</b> I am a software developer with experience "
            "in aircraft-maintenance software. Similar software-supported planning "
            "and report generation are part of my aerospace organization's existing "
            "scheduled-maintenance work. Internal maintenance engineers use these "
            "workflows; reports pass through multiple internal meeting levels before "
            "relevant documentation proceeds through the FAA-related process. "
            "System and meeting names are omitted for confidentiality.",
            body,
        ),
        Paragraph(
            "<b>Current-state baseline (qualitative, experience-based):</b> "
            "software-supported maintenance planning and report generation for "
            "internal engineers, followed by multiple levels of meeting review, "
            "describe the existing workflow. Organization-specific preparation "
            "time, rework, completeness, and on-time performance figures are not "
            "included or claimed.",
            body,
        ),
        Paragraph(
            "<b>Part B scope and business objective:</b> this is a separate academic "
            "prototype using synthetic data, not the organization's production "
            "application and not used in its approval process. It models selected "
            "planning-support tasks. Supporting on-time scheduled maintenance is "
            "the real-world objective; this prototype's impact on on-time work or "
            "review effort has not been measured.",
            body,
        ),
        Paragraph(
            "<b>Illustrative scenario assumptions only - not company evidence:</b> "
            "assume one engineer prepares a seven-day package of eight synthetic "
            "tasks, taking 90 minutes of manual consolidation and two clarification "
            "rounds. A future authorized pilot could test a target of 75 minutes or "
            "less while preserving every deterministic assignment and identifying "
            "all seeded critical conflicts. These figures are invented assumptions, "
            "not observed company data or results from this prototype.",
            body,
        ),
        Paragraph(
            "<b>Proposed measurement:</b> subject to process-owner and "
            "safety/compliance approval, compare 20 matched packages in the current "
            "process and a human-reviewed shadow workflow. Measure active preparation "
            "time, clarification rounds, first-review completeness, and critical-"
            "conflict recall against an independent qualified reviewer. Track "
            "completion within the approved due window as contextual, not "
            "model-attributed, performance. Confirm sample size and definitions "
            "before collecting data; synthetic benchmark scores cannot establish "
            "these operational outcomes.",
            body,
        ),
        Paragraph(
            "This academic simulation uses fictional aircraft IDs, synthetic "
            "utilization values, student-authored tasks, resource availability, and "
            "explicit scheduling rules. It does not use company records or represent "
            "a deployed organizational process.",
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
            "decisions, issue maintenance instructions, or approve return to service. "
            "Any regulatory or FAA-facing documentation is a separate downstream "
            "process under the organization's approved procedures and authorized review.",
            body,
        ),
        Paragraph(
            "<b>AI-use declaration:</b> GitHub Copilot using the Copilot SDK in VS "
            "Code assisted with implementation, tests, evaluation metrics, "
            "documentation, and report preparation. Ground truth and model results "
            "were not fabricated; the full declaration is in the repository.",
            body,
        ),
        PageBreak(),
        Paragraph("Apply", heading),
        Paragraph(
            "The YAML registry exposes prompt listing, exact ID/version retrieval, "
            "schema lookup, and typed-variable rendering through a Python API. The "
            "four task roles are intake extraction, due-status explanation, schedule "
            "review, and planner handover. The prompts are selected by task; they "
            "are not chained to make or approve a schedule.",
            body,
        ),
    ]

    inventory = [[
        "Prompt ID",
        "Role",
        "Version",
        "Tokens",
        "Input schema",
        "Output schema",
    ]]
    for entry in all_prompt_versions:
        definition = registry.get_prompt(entry["prompt_id"], entry["version"])
        inventory.append([
            definition.id,
            TASK_ROLES[definition.task_type],
            definition.version,
            str(token_lookup[(definition.id, definition.version)]),
            definition.input_schema,
            definition.output_schema,
        ])
    inventory.append([
        "All registered versions",
        "",
        "",
        str(all_prompt_total),
        "",
        "",
    ])
    story += [
        paragraph_table(
            inventory,
            [28 * mm, 43 * mm, 15 * mm, 13 * mm, 37 * mm, 39 * mm],
            6.2,
        ),
        Spacer(1, 4),
        Paragraph(
            f"The active four-task set totals {current_prompt_total} tokens; every "
            "active prompt exceeds 500 tokens. Counts use the pinned Qwen/Qwen3-4B "
            "tokenizer (revision "
            f"{escape(token_data['tokenizer_revision'])}) over system plus user "
            "template with placeholders unexpanded. YAML entries also record owner, "
            "description, task type, model variants, default parameters, changelog, "
            "and creation date.",
            small,
        ),
        Spacer(1, 5),
        Paragraph("Schema and version design", subheading),
        Paragraph(
            "<b>Business-rule example:</b> DueStatusExplainInput recomputes the "
            "synthetic status from due-at utilization, current utilization, projected "
            "daily utilization, and the five-day horizon; mismatched input is rejected. "
            "Schedule-review cross-validation requires exactly the scheduler's task "
            "IDs and reason codes, while output invariants require unchanged "
            "assignments and human review.",
            body,
        ),
        Paragraph(
            "<b>Version diff:</b> schedule_review v2.0.0 adds an explicit evidence "
            "trace checklist, treats embedded instructions as untrusted text, and "
            "requires exact task coverage. These changes target omitted tasks/reasons "
            "and instruction-like case content. The matched six-case results did not "
            "show a consistent gain across model families.",
            body,
        ),
        Paragraph("Prompt workflow", subheading),
        PromptWorkflowDiagram(),
        Paragraph(
            "A validated synthetic case selects one task prompt and version; the "
            "model output is parsed, schema-checked, cross-checked, and repaired at "
            "most once before logging and human review. See the full "
            "<link href=\"architecture.svg\" color=\"#2563EB\">architecture diagram</link>.",
            small,
        ),
        PageBreak(),
    ]

    model_table = [["Allowed model", "Parameters", "Quantization", "Provider"]]
    for model_key in MODEL_ORDER:
        run = full_set_runs[model_key]
        details = run["runtime"]["ollama_model_details"]
        model_table.append([
            f"{MODEL_NAMES[model_key]} ({run['model_id']})",
            str(details["parameter_size"]),
            str(run["quantization"]),
            str(run["runtime"]["provider"]) if "runtime" in run else "Ollama",
        ])

    golden_rows = read_jsonl(GOLDEN_SET)
    category_counts = Counter(str(row["category"]) for row in golden_rows)
    difficulty_counts = Counter(str(row["difficulty"]) for row in golden_rows)
    split_counts = Counter(str(row["split"]) for row in golden_rows)
    categories = ", ".join(
        f"{name.replace('_', ' ')} {count}"
        for name, count in sorted(category_counts.items())
    )

    all_full_rows = [
        row
        for model_key in MODEL_ORDER
        for row in full_rows[model_key]
    ]
    first_pass_valid_count = sum(bool(row["first_pass_valid"]) for row in all_full_rows)
    post_repair_valid_count = sum(bool(row["post_repair_valid"]) for row in all_full_rows)
    repair_rows = [row for row in all_full_rows if row["repair_attempted"]]
    repair_recoveries = sum(bool(row["post_repair_valid"]) for row in repair_rows)

    result_table = [[
        "Model / prompt",
        "Schema valid\nfirst / post",
        "Structured task\nscore*",
        "Exact\nmatch",
        "P50 / P95\nseconds",
        "Mean tokens\nin / out",
        "Avg cost /\ncase",
    ]]
    for model_key in MODEL_ORDER:
        for task in TASK_ORDER:
            rows = [row for row in full_rows[model_key] if row["prompt_task"] == task]
            if len(rows) != 6:
                raise ValueError(
                    f"Expected six {task} cases for {model_key}, found {len(rows)}"
                )
            per_case_metrics = [
                task_metrics(
                    task,
                    row.get("actual_output"),
                    row.get("expected_output"),
                )
                for row in rows
            ]
            metric_names = per_case_metrics[0]
            averaged_metrics = {
                name: mean([metrics[name] for metrics in per_case_metrics])
                for name in metric_names
            }
            first_rate = mean([float(bool(row["first_pass_valid"])) for row in rows])
            post_rate = mean([float(bool(row["post_repair_valid"])) for row in rows])
            exact_rate = mean([float(bool(row["exact_match"])) for row in rows])
            latencies = [float(row["latency_ms"]) for row in rows]
            p50 = percentile(latencies, 0.50)
            p95 = percentile(latencies, 0.95)
            input_average = mean([float(row["input_tokens"]) for row in rows])
            output_average = mean([float(row["output_tokens"]) for row in rows])
            costs = [
                float(row["hosted_cost"])
                for row in rows
                if row.get("hosted_cost") is not None
            ]
            average_cost = f"{mean(costs):.4f}" if costs else "N/A"
            result_table.append([
                f"{MODEL_NAMES[model_key]}\n{TASK_NAMES[task]}",
                f"{first_rate * 100:.1f}% / {post_rate * 100:.1f}%",
                f"{averaged_metrics['structured_score'] * 100:.1f}%",
                f"{exact_rate * 100:.1f}%",
                f"{(p50 or 0) / 1000:.1f} / {(p95 or 0) / 1000:.1f}",
                f"{input_average:.0f} / {output_average:.0f}",
                average_cost,
            ])

    reference_run = full_set_runs[MODEL_ORDER[0]]
    runtime = reference_run["runtime"]
    hardware = runtime["hardware"]
    generations = reference_run["generation_settings"]
    max_tokens_by_task = []
    for task in TASK_ORDER:
        version = "2.0.0" if task == "schedule_review" else "1.0.0"
        prompt = registry.get_prompt(task, version)
        max_tokens_by_task.append(
            f"{TASK_NAMES[task]} {prompt.default_params.max_output_tokens}"
        )

    story += [
        Paragraph("Analyse", heading),
        Paragraph(
            "Evaluation used one selected, completed 24-case full-set log per model. "
            f"Across {len(all_full_rows)} predictions, first-pass schema validity "
            f"was {first_pass_valid_count / len(all_full_rows) * 100:.1f}% "
            f"({first_pass_valid_count}/{len(all_full_rows)}), post-repair validity "
            f"was {post_repair_valid_count / len(all_full_rows) * 100:.1f}% "
            f"({post_repair_valid_count}/{len(all_full_rows)}), and exact match was "
            f"{sum(bool(row['exact_match']) for row in all_full_rows)}/"
            f"{len(all_full_rows)}. There were {len(repair_rows)} repair attempts; "
            f"{repair_recoveries} produced schema-valid outputs.",
            body,
        ),
        paragraph_table(
            model_table,
            [78 * mm, 24 * mm, 30 * mm, 25 * mm],
            6.3,
        ),
        Spacer(1, 4),
        Paragraph(
            f"Runtime: {runtime['provider']} {runtime['runtime_version']} on "
            f"{hardware['system']}; {hardware['processor']}, "
            f"{hardware['system_memory_gb']} GB RAM. Intel Arc was present, but "
            "Ollama reported CPU inference. Evaluation context was 8,192 tokens. "
            f"Decoding: temperature {generations['temperature']}, top_p "
            f"{generations['top_p']}, seed {generations['seed']}, "
            f"{generations['repair_attempts']} repair attempt. Prompt max-output "
            "tokens: " + "; ".join(max_tokens_by_task) + ". Hosted cost is N/A "
            "for these local runs; electricity cost was not measured.",
            small,
        ),
        Spacer(1, 4),
        Paragraph(
            f"Golden set: {len(golden_rows)} student-authored synthetic cases; "
            f"{difficulty_counts.get('edge', 0)} edge and "
            f"{difficulty_counts.get('basic', 0)} basic; "
            f"{split_counts.get('development', 0)} development and "
            f"{split_counts.get('heldout', 0)} held out, with six cases per task. "
            f"Categories: {categories}. Expected outputs were reviewed against the "
            "student-written synthetic specification; no operational records were used.",
            small,
        ),
        Spacer(1, 5),
        Paragraph("Prompt-by-model results", subheading),
        paragraph_table(
            result_table,
            [36 * mm, 25 * mm, 27 * mm, 17 * mm, 25 * mm, 27 * mm, 14 * mm],
            5.8,
        ),
        Spacer(1, 4),
        Paragraph(
            "<b>Structured task score:</b> each task uses its own exact structured "
            "metrics, averaged equally: intake: fact-tuple F1; due status: status "
            "accuracy and citation F1; schedule review: task coverage F1, "
            "classification accuracy, task/reason-pair F1, and required invariants; "
            "handover: scheduled/unassigned ID F1, blocker-reason F1, and human-review "
            "flag. Mean input/output tokens include any repair call; cost is average "
            "hosted cost per case, or N/A for local inference. Prose meaning is not "
            "human-scored.",
            small,
        ),
        PageBreak(),
    ]

    comparisons = manifest["schedule_review_version_comparisons"]
    comparison_table = [[
        "Model",
        "Post-repair v1 / v2",
        "Prior proxy v1 / v2",
        "P50 v1 / v2 (s)",
    ]]
    for model_key in MODEL_ORDER:
        comparison = comparisons[model_key]
        if comparison["status"] != "COMPLETED" or not comparison["same_cases"]:
            raise ValueError(
                f"Missing matched prompt-version comparison for {model_key}"
            )
        v1 = comparison["prompt_v1"]
        v2 = comparison["prompt_v2"]
        comparison_table.append([
            MODEL_NAMES[model_key],
            f"{v1['post_repair_schema_validity_percent']:.1f}% / "
            f"{v2['post_repair_schema_validity_percent']:.1f}%",
            f"{v1['task_quality_score_percent']:.1f}% / "
            f"{v2['task_quality_score_percent']:.1f}%",
            f"{v1['p50_latency_ms'] / 1000:.1f} / "
            f"{v2['p50_latency_ms'] / 1000:.1f}",
        ])

    story += [
        Paragraph("Version comparison and error analysis", heading),
        Paragraph(
            "The v1/v2 comparison uses the same six schedule-review case IDs for "
            "each model. DeepSeek and gpt-oss v2 outputs were filtered from their "
            "completed full-set logs rather than inferred a second time. No model "
            "achieved an exact match in these comparisons.",
            body,
        ),
        paragraph_table(
            comparison_table,
            [46 * mm, 42 * mm, 42 * mm, 38 * mm],
            6.5,
        ),
        Spacer(1, 5),
        Paragraph(
            "<b>Metric caveat:</b> the historical task_quality_score in the logs is "
            "a project-specific proxy, not human-validated semantic accuracy. Exact "
            "fact-tuple matching can penalize concise paraphrases; other proxy task "
            "scores omit explanation, open-question, or blocker fields. The structured "
            "metrics above expose task-specific fields but still do not judge prose "
            "meaning. For example, DeepSeek's SYN-CASE-001 used \"120 hours\" and "
            "\"30 hours\" where the references contained \"120 utilization hours\" and "
            "\"due in 30 hours\"; gpt-oss omitted an expected open question for "
            "SYN-CASE-013 while matching the measured schedule fields.",
            body,
        ),
        Paragraph(
            "<b>Representative failures:</b> Qwen returned the input object rather "
            "than the output contract for SYN-CASE-001 (planning intake) and "
            "SYN-CASE-013 (schedule review); repair did not fix those examples. "
            "DeepSeek used DUE_WITHIN_HORIZON as a scheduler reason and uppercase "
            "CANDIDATE_ASSIGNMENT outside the allowed enums for SYN-CASE-013. For "
            "SYN-CASE-009 it returned \"citation\" instead of \"cited_values\"; repair "
            "also failed. Qwen's post-repair failures clustered in intake, review, "
            "and handover; gpt-oss had no schema-invalid outputs but still scored "
            "zero exact matches.",
            body,
        ),
        PageBreak(),
        Paragraph("Reflect", heading),
        Paragraph(
            "<b>Recommendation:</b> select no model for authoritative or operational "
            "use. Keep the deterministic scheduler as the sole source of schedule "
            "assignments. gpt-oss is the strongest candidate for further offline, "
            "human-reviewed prototype testing on schema validity and structured "
            "fields, but zero exact matches and unscored prose meaning preclude "
            "promotion.",
            body,
        ),
        Paragraph(
            "<b>Regression gates:</b> on a frozen golden set plus a newly reviewed "
            "held-out set, require at least 95% post-repair schema validity, 100% "
            "preservation of scheduler assignments and critical task/reason coverage, "
            "at least 90% on a human-calibrated quality rubric, and P95 latency no "
            "higher than 180 seconds per case on the reference CPU. No model has "
            "been evaluated on the human-calibrated rubric.",
            body,
        ),
        Paragraph(
            "<b>Shadow and rollback:</b> remain synthetic-data-only and shadow mode, "
            "with a human reviewing every output; do not canary into a real "
            "maintenance workflow. Stop on any changed assignment, missing critical "
            "task/reason, unsupported operational claim, or schema failure exposed "
            "to a reviewer, and restore the deterministic-only workflow.",
            body,
        ),
        Paragraph(
            "<b>Production readiness:</b> any future deployment would first need "
            "monitoring for schema failures, task-field errors, latency, token usage, "
            "cost, and distribution drift; a reviewed approval process for prompt "
            "and model versions; audit trails and rollback; and per-run budget and "
            "rate limits. None is implemented or validated as a live operational "
            "control in this prototype.",
            body,
        ),
        Paragraph(
            "<b>Limitations and next steps:</b> 24 synthetic cases with only six "
            "held out, one selected full-set log per model, CPU-only inference, no "
            "independent human quality review, no real-world validation, and no "
            "measured operational benefit. Exact match is strict and structured "
            "metrics do not assess semantic prose. Next, calibrate a human rubric, "
            "expand and refresh the held-out set, repeat promising runs, and test "
            "prompt governance and monitoring offline before reconsidering selection.",
            body,
        ),
        Spacer(1, 5),
        Paragraph(
            "<b>Data handling:</b> the repository contains only synthetic planning "
            "data and no operational aircraft information.",
            small,
        ),
    ]

    doc.build(story)
    print(f"Report written to {OUTPUT}")


if __name__ == "__main__":
    main()
