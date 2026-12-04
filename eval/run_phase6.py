from __future__ import annotations

import json
import os
import platform
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from eval.evaluate import AdapterError, evaluate, load_cases, load_config


RESULTS = PROJECT_ROOT / "eval" / "results"
OLLAMA_BASE = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
PHASE6_PATH = RESULTS / "phase6_manifest.json"


def fetch_json(url: str, payload: dict[str, object] | None = None) -> dict[str, Any]:
    if payload is None:
        request = urllib.request.Request(url, method="GET")
    else:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise AdapterError(f"cannot query local Ollama runtime: {exc}") from exc
    if not isinstance(result, dict):
        raise AdapterError(f"unexpected JSON response from {url}")
    return result


def runtime_metadata() -> tuple[dict[str, object], dict[str, dict[str, object]]]:
    version = fetch_json(OLLAMA_BASE + "/api/version").get("version")
    tags = fetch_json(OLLAMA_BASE + "/api/tags").get("models", [])
    installed = {
        str(item["name"]): item
        for item in tags
        if isinstance(item, dict) and "name" in item
    }
    return (
        {
            "provider": "Ollama",
            "runtime_version": version,
            "endpoint": OLLAMA_BASE,
            "hardware": {
                "system": platform.platform(),
                "processor": platform.processor() or "not reported",
                "gpu": None,
            },
        },
        installed,
    )


def save_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")


def write_run_outputs(
    model_key: str,
    run_key: str,
    result: dict[str, object],
) -> tuple[Path, Path]:
    RESULTS.mkdir(parents=True, exist_ok=True)
    per_case_path = RESULTS / f"{model_key}_{run_key}_ollama.jsonl"
    summary_path = RESULTS / f"{model_key}_{run_key}_ollama.summary.json"
    with per_case_path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in result["per_case"]:
            handle.write(json.dumps(row, sort_keys=True))
            handle.write("\n")
    save_json(summary_path, result["summary"])
    return per_case_path, summary_path


def run_evaluation(
    model_key: str,
    model: dict[str, str],
    runtime: dict[str, object],
    run_key: str,
    prompt_task: str | None,
    prompt_version: str | None,
    expected_case_ids: list[str],
) -> dict[str, object]:
    started_at = datetime.now(timezone.utc).isoformat()
    ollama_details = runtime.get("ollama_model_details")
    quantization = (
        str(ollama_details.get("quantization_level"))
        if isinstance(ollama_details, dict)
        and ollama_details.get("quantization_level")
        else model["quantization"]
    )
    metadata: dict[str, object] = {
        "model_key": model_key,
        "model_id": model["model_id"],
        "runtime_model_name": model["local_name"],
        "quantization": quantization,
        "context_length": int(model["context_length"]),
        "generation_settings": {
            "temperature": 0.0,
            "top_p": 1.0,
            "seed": 0,
            "max_output_tokens": "prompt-specific default; repair uses the same limit",
            "repair_attempts": 1,
        },
        "runtime": runtime,
        "started_at": started_at,
        "run_key": run_key,
        "expected_case_ids": expected_case_ids,
    }
    try:
        result = evaluate(
            model_key,
            prompt_version,
            prompt_task,
            None,
            "ollama",
        )
    except (AdapterError, OSError, ValueError) as exc:
        metadata.update(
            {
                "status": "NOT_RUN",
                "reason": str(exc),
                "finished_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        return metadata

    per_case_path, summary_path = write_run_outputs(model_key, run_key, result)
    summary = result["summary"]
    status = str(summary["run_status"])
    metadata.update(
        {
            "status": "COMPLETED" if status == "COMPLETED" else "NOT_RUN",
            "reason": None if status == "COMPLETED" else "Inference was incomplete.",
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "summary": summary,
            "per_case_log": str(per_case_path.relative_to(PROJECT_ROOT)),
            "summary_file": str(summary_path.relative_to(PROJECT_ROOT)),
        }
    )
    if status != "COMPLETED":
        metadata["incomplete_case_errors"] = [
            {
                "case_id": row["case_id"],
                "error": row["inference_error"],
            }
            for row in result["per_case"]
            if row["inference_error"]
        ]
    return metadata


def compare_schedule_review_versions(
    v1_run: dict[str, object],
    v2_run: dict[str, object],
    expected_case_ids: list[str],
) -> dict[str, object]:
    if (
        v1_run.get("status") != "COMPLETED"
        or v2_run.get("status") != "COMPLETED"
    ):
        return {
            "status": "NOT_RUN",
            "case_ids": expected_case_ids,
            "same_cases": True,
            "reason": "Both prompt-version runs must complete before comparison.",
        }
    v1_path = PROJECT_ROOT / str(v1_run["per_case_log"])
    v2_path = PROJECT_ROOT / str(v2_run["per_case_log"])
    v2_rows = [
        json.loads(line)
        for line in v2_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    v1_rows = [
        json.loads(line)
        for line in v1_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    v2_by_id = {
        row["case_id"]: row
        for row in v2_rows
        if row["prompt_task"] == "schedule_review"
    }
    v1_by_id = {row["case_id"]: row for row in v1_rows}
    same_cases = set(v2_by_id) == set(v1_by_id) == set(expected_case_ids)
    return {
        "status": "COMPLETED" if same_cases else "NOT_RUN",
        "case_ids": expected_case_ids,
        "same_cases": same_cases,
        "prompt_v1": {
            "version": "1.0.0",
            "exact_match_percent": v1_run["summary"]["exact_match_percent"],
            "first_pass_schema_validity_percent": v1_run["summary"][
                "first_pass_schema_validity_percent"
            ],
            "post_repair_schema_validity_percent": v1_run["summary"][
                "post_repair_schema_validity_percent"
            ],
            "task_quality_score_percent": v1_run["summary"].get(
                "task_quality_score_percent"
            ),
            "p50_latency_ms": v1_run["summary"]["p50_latency_ms"],
            "p95_latency_ms": v1_run["summary"]["p95_latency_ms"],
        },
        "prompt_v2": {
            "version": "2.0.0",
            "exact_match_percent": _rate(v2_by_id.values(), "exact_match"),
            "first_pass_schema_validity_percent": _rate(
                v2_by_id.values(), "first_pass_valid"
            ),
            "post_repair_schema_validity_percent": _rate(
                v2_by_id.values(), "post_repair_valid"
            ),
            "task_quality_score_percent": round(
                sum(float(row["task_quality_score"]) for row in v2_by_id.values())
                / len(v2_by_id)
                * 100,
                2,
            ) if v2_by_id else None,
            "p50_latency_ms": _percentile(
                [float(row["latency_ms"]) for row in v2_by_id.values()], 0.5
            ),
            "p95_latency_ms": _percentile(
                [float(row["latency_ms"]) for row in v2_by_id.values()], 0.95
            ),
        },
    }


def _rate(rows: Any, key: str) -> float | None:
    values = [bool(row[key]) for row in rows]
    return round(sum(values) / len(values) * 100, 2) if values else None


def _percentile(values: list[float], rank: float) -> float | None:
    from eval.metrics import percentile

    return percentile(values, rank)


def main() -> None:
    runtime, installed = runtime_metadata()
    allowed = load_config()
    golden_cases = load_cases(None, None)
    review_cases = [
        str(case["case_id"])
        for case in golden_cases
        if case["prompt_task"] == "schedule_review"
    ]
    runs: list[dict[str, object]] = []
    comparisons: dict[str, object] = {}
    for model_key, model in allowed.items():
        local_name = model["local_name"]
        installed_model = installed.get(local_name)
        model_runtime = dict(runtime)
        model_runtime["model_digest"] = (
            installed_model.get("digest") if installed_model else None
        )
        model_runtime["ollama_model_details"] = None
        if installed_model:
            details = fetch_json(
                OLLAMA_BASE + "/api/show",
                {"model": local_name},
            ).get("details", {})
            model_runtime["ollama_model_details"] = details

        if not installed_model:
            for run_key, prompt_task, prompt_version, case_ids in (
                ("full_registered", None, None, [str(case["case_id"]) for case in golden_cases]),
                ("schedule_review_v1", "schedule_review", "1.0.0", review_cases),
                ("schedule_review_v2", "schedule_review", "2.0.0", review_cases),
            ):
                entry = {
                    "model_key": model_key,
                    "model_id": model["model_id"],
                    "runtime_model_name": local_name,
                    "quantization": model["quantization"],
                    "prompt_task": prompt_task,
                    "prompt_version": prompt_version,
                    "status": "NOT_RUN",
                    "reason": f"Checkpoint {local_name!r} is not installed in the available local Ollama runtime.",
                    "expected_case_ids": case_ids,
                    "runtime": model_runtime,
                }
                runs.append(entry)
            comparisons[model_key] = {
                "status": "NOT_RUN",
                "case_ids": review_cases,
                "same_cases": True,
                "reason": "The required model checkpoint is unavailable.",
            }
            continue

        full = run_evaluation(
            model_key,
            model,
            model_runtime,
            "full_registered",
            None,
            None,
            [str(case["case_id"]) for case in golden_cases],
        )
        runs.append(full)

        v1 = run_evaluation(
            model_key,
            model,
            model_runtime,
            "schedule_review_v1",
            "schedule_review",
            "1.0.0",
            review_cases,
        )
        runs.append(v1)
        v2 = run_evaluation(
            model_key,
            model,
            model_runtime,
            "schedule_review_v2",
            "schedule_review",
            "2.0.0",
            review_cases,
        )
        runs.append(v2)
        comparisons[model_key] = compare_schedule_review_versions(
            v1,
            v2,
            review_cases,
        )

    manifest = {
        "phase": 6,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "data/golden_set.jsonl",
        "full_case_count": len(golden_cases),
        "schedule_review_case_ids": review_cases,
        "runtime": runtime,
        "runs": runs,
        "schedule_review_version_comparisons": comparisons,
        "limitations": [
            "Only completed local model inference is reported as evaluated.",
            "Unavailable or incomplete runs are marked NOT_RUN; no values are estimated.",
            "Held-out cases were not used for prompt tuning.",
        ],
    }
    save_json(PHASE6_PATH, manifest)
    print(json.dumps(manifest, indent=2, sort_keys=True))
    print(f"Phase 6 manifest: {PHASE6_PATH}")


if __name__ == "__main__":
    main()
