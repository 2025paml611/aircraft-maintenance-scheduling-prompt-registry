from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from eval.metrics import exact_match, percentile, task_metrics, task_quality_score
from registry.registry import PromptRegistry
from schemas.prompts import (
    validate_due_explanation_against_input,
    validate_handover_against_input,
    validate_intake_against_input,
    validate_schedule_review_against_input,
)


GOLDEN_SET = PROJECT_ROOT / "data" / "golden_set.jsonl"
CONFIG = PROJECT_ROOT / "models" / "config.yaml"
RESULTS = PROJECT_ROOT / "eval" / "results"


class AdapterError(RuntimeError):
    pass


class OpenAICompatibleAdapter:
    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        self.endpoint = os.getenv(
            "EVALUATION_API_BASE",
            "https://api.openai.com/v1/chat/completions",
        )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        parameters: Any,
    ) -> tuple[str, int, int, float | None]:
        api_key = os.getenv("EVALUATION_API_KEY")
        if not api_key:
            raise AdapterError(
                "EVALUATION_API_KEY is required for OpenAI-compatible inference"
            )
        payload = {
            "model": self.model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": parameters.temperature,
            "top_p": parameters.top_p,
            "max_tokens": parameters.max_output_tokens,
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise AdapterError(f"inference request failed: {exc}") from exc
        elapsed = time.perf_counter() - started
        text = body["choices"][0]["message"]["content"]
        usage = body.get("usage") or {}
        return (
            text,
            int(usage.get("prompt_tokens", 0)),
            int(usage.get("completion_tokens", 0)),
            float(body["usage"]["cost"]) if body.get("usage", {}).get("cost") is not None else None,
        )


class OllamaAdapter:
    def __init__(self, model_id: str, model_name: str, context_length: int) -> None:
        self.model_id = model_id
        self.model_name = model_name
        self.context_length = context_length
        self.endpoint = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        parameters: Any,
    ) -> tuple[str, int, int, float | None]:
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "format": "json",
            "stream": False,
            "think": False,
            "options": {
                "temperature": parameters.temperature,
                "top_p": parameters.top_p,
                "num_predict": parameters.max_output_tokens,
                "num_ctx": self.context_length,
                "seed": 0,
            },
        }
        request = urllib.request.Request(
            self.endpoint + "/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise AdapterError(f"Ollama inference request failed: {exc}") from exc
        try:
            text = body["message"]["content"]
            input_tokens = int(body.get("prompt_eval_count", 0))
            output_tokens = int(body.get("eval_count", 0))
        except (KeyError, TypeError, ValueError) as exc:
            raise AdapterError(f"unexpected Ollama response: {exc}") from exc
        return text, input_tokens, output_tokens, None


class MockAdapter:
    def __init__(self, model_id: str) -> None:
        self.model_id = model_id

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        parameters: Any,
    ) -> tuple[str, int, int, float | None]:
        del system_prompt, user_prompt, parameters
        raise AdapterError(
            "mock adapter requires --mock-output; no model output is being fabricated"
        )


def load_config() -> dict[str, dict[str, str]]:
    with CONFIG.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    return config["allowed_models"]


def strip_reasoning(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def parse_json(text: str) -> dict[str, object]:
    text = strip_reasoning(text)
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1]) if len(lines) >= 3 else text
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"strict JSON parsing failed: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("model output must be one JSON object")
    return value


def validate_business_rules(
    prompt_task: str,
    source: BaseModel,
    expected: BaseModel,
) -> None:
    if prompt_task == "planning_intake":
        validate_intake_against_input(expected, source)
    elif prompt_task == "due_status_explain":
        validate_due_explanation_against_input(expected, source)
    elif prompt_task == "schedule_review":
        validate_schedule_review_against_input(expected, source)
    elif prompt_task == "planner_handover":
        validate_handover_against_input(expected, source)


def load_cases(prompt_task: str | None, split: str | None) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []
    with GOLDEN_SET.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            case = json.loads(line)
            if prompt_task and case["prompt_task"] != prompt_task:
                continue
            if split and case["split"] != split:
                continue
            cases.append(case)
    return cases


def evaluate(
    model_key: str,
    prompt_version: str | None,
    prompt_task: str | None,
    split: str | None,
    adapter_name: str,
) -> dict[str, object]:
    allowed = load_config()
    if model_key not in allowed:
        raise AdapterError(
            f"model {model_key!r} is not permitted; choose {sorted(allowed)}"
        )
    model = allowed[model_key]
    if adapter_name == "openai-compatible":
        adapter = OpenAICompatibleAdapter(model["model_id"])
    elif adapter_name == "ollama":
        adapter = OllamaAdapter(
            model["model_id"],
            model["local_name"],
            int(model["context_length"]),
        )
    elif adapter_name == "mock":
        adapter = MockAdapter(model["model_id"])
    else:
        raise AdapterError(f"unknown adapter {adapter_name!r}")

    registry = PromptRegistry()
    cases = load_cases(prompt_task, split)
    if not cases:
        raise AdapterError("no golden-set cases matched the filters")

    per_case: list[dict[str, object]] = []
    for case in cases:
        task = str(case["prompt_task"])
        version = prompt_version or (
            "2.0.0" if task == "schedule_review" else "1.0.0"
        )
        if prompt_version and task != prompt_task:
            continue
        rendered = registry.render_prompt(
            task,
            version,
            model["variant"],
            {"input_json": json.dumps(case["input"], sort_keys=True)},
        )
        input_schema = registry.get_schema(task, version, "input")
        output_schema = registry.get_schema(task, version, "output")
        source = input_schema.model_validate(case["input"])
        expected_dict = dict(case["expected_output"])

        started = time.perf_counter()
        first_error: str | None = None
        repair_attempted = False
        post_repair_error: str | None = None
        actual_dict: dict[str, object] | None = None
        raw_output: str | None = None
        input_tokens = 0
        output_tokens = 0
        hosted_cost: float | None = None
        inference_error: str | None = None
        try:
            raw, input_tokens, output_tokens, hosted_cost = adapter.generate(
                rendered.system_prompt,
                rendered.user_prompt,
                rendered.parameters,
            )
            raw_output = raw
            try:
                actual_dict = parse_json(raw)
                actual = output_schema.model_validate(actual_dict)
                validate_business_rules(task, source, actual)
            except (ValueError, ValidationError) as exc:
                first_error = str(exc)
        except AdapterError as exc:
            inference_error = str(exc)

        if first_error and isinstance(
            adapter, (OpenAICompatibleAdapter, OllamaAdapter)
        ):
            repair_attempted = True
            repair_prompt = (
                rendered.user_prompt
                + "\n\nThe previous result was invalid. Return only one corrected "
                "JSON object matching the declared schema. Validation error:\n"
                + first_error
            )
            try:
                raw, repair_input, repair_output, repair_cost = adapter.generate(
                    rendered.system_prompt,
                    repair_prompt,
                    rendered.parameters,
                )
                raw_output = raw
                input_tokens += repair_input
                output_tokens += repair_output
                hosted_cost = (
                    (hosted_cost or 0) + repair_cost
                    if repair_cost is not None
                    else hosted_cost
                )
                actual_dict = parse_json(raw)
                actual = output_schema.model_validate(actual_dict)
                validate_business_rules(task, source, actual)
                post_repair_error = None
            except (AdapterError, ValueError, ValidationError) as exc:
                post_repair_error = str(exc)

        latency = time.perf_counter() - started
        first_valid = first_error is None and inference_error is None
        post_valid = (
            post_repair_error is None
            if repair_attempted
            else first_valid
        )
        quality_match = (
            exact_match(actual_dict, expected_dict)
            if actual_dict is not None
            else False
        )
        quality_score = task_quality_score(task, actual_dict, expected_dict)
        structured_metrics = task_metrics(task, actual_dict, expected_dict)
        per_case.append(
            {
                "case_id": case["case_id"],
                "prompt_task": task,
                "prompt_version": version,
                "model_key": model_key,
                "model_id": model["model_id"],
                "split": case["split"],
                "category": case["category"],
                "difficulty": case["difficulty"],
                "first_pass_valid": first_valid,
                "repair_attempted": repair_attempted,
                "post_repair_valid": post_valid,
                "exact_match": quality_match,
                "task_quality_score": round(quality_score, 4),
                "task_metrics": {
                    name: round(value, 4)
                    for name, value in structured_metrics.items()
                },
                "first_error": first_error,
                "post_repair_error": post_repair_error,
                "inference_error": inference_error,
                "latency_ms": round(latency * 1000, 3),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "hosted_cost": hosted_cost,
                "raw_output": raw_output,
                "expected_output": expected_dict,
                "actual_output": actual_dict,
            }
        )

    def rate(field: str) -> float:
        return round(
            sum(bool(row[field]) for row in per_case) / len(per_case) * 100,
            2,
        )

    latencies = [float(row["latency_ms"]) for row in per_case]
    summary = {
        "model_key": model_key,
        "model_id": model["model_id"],
        "prompt_task": prompt_task,
        "prompt_version": prompt_version,
        "split": split,
        "adapter": adapter_name,
        "run_status": (
            "COMPLETED"
            if all(row["inference_error"] is None for row in per_case)
            else "INCOMPLETE"
        ),
        "case_count": len(per_case),
        "first_pass_schema_validity_percent": rate("first_pass_valid"),
        "post_repair_schema_validity_percent": rate("post_repair_valid"),
        "exact_match_percent": rate("exact_match"),
        "task_quality_score_percent": round(
            sum(float(row["task_quality_score"]) for row in per_case)
            / len(per_case)
            * 100,
            2,
        ),
        "repair_attempt_count": sum(row["repair_attempted"] for row in per_case),
        "p50_latency_ms": percentile(latencies, 0.50),
        "p95_latency_ms": percentile(latencies, 0.95),
        "input_tokens": sum(int(row["input_tokens"]) for row in per_case),
        "output_tokens": sum(int(row["output_tokens"]) for row in per_case),
        "hosted_cost": sum(
            float(row["hosted_cost"])
            for row in per_case
            if row["hosted_cost"] is not None
        )
        if any(row["hosted_cost"] is not None for row in per_case)
        else None,
    }
    task_metric_values: dict[str, dict[str, list[float]]] = {}
    for row in per_case:
        task = str(row["prompt_task"])
        metrics = row["task_metrics"]
        if not isinstance(metrics, dict):
            continue
        task_values = task_metric_values.setdefault(task, {})
        for name, value in metrics.items():
            task_values.setdefault(str(name), []).append(float(value))
    summary["structured_task_metrics"] = {
        task: {
            name: round(sum(values) / len(values), 4)
            for name, values in metrics.items()
            if values
        }
        for task, metrics in task_metric_values.items()
    }
    return {"summary": summary, "per_case": per_case}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate permitted models against the synthetic golden set."
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Allowed model key from models/config.yaml",
    )
    parser.add_argument("--prompt-version")
    parser.add_argument("--prompt-task")
    parser.add_argument("--split", choices=["development", "heldout"])
    parser.add_argument(
        "--adapter",
        choices=["openai-compatible", "ollama", "mock"],
        default="openai-compatible",
    )
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    args = parser.parse_args()

    result = evaluate(
        args.model,
        args.prompt_version,
        args.prompt_task,
        args.split,
        args.adapter,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = result["summary"]
    prefix = (
        f"{args.model}_{args.prompt_task or 'all'}"
        f"_{args.prompt_version or 'registered'}"
    )
    per_case_path = args.output_dir / f"{prefix}.jsonl"
    summary_path = args.output_dir / f"{prefix}.summary.json"
    with per_case_path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in result["per_case"]:
            handle.write(json.dumps(row, sort_keys=True))
            handle.write("\n")
    with summary_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    print(f"Per-case log: {per_case_path}")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
