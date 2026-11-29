from __future__ import annotations

import argparse
import json
from pathlib import Path

import tokenizers
from tokenizers import Tokenizer

from registry.registry import PromptRegistry


DEFAULT_TOKENIZER = "Qwen/Qwen3-4B"
DEFAULT_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"
MINIMUM_PER_PROMPT = 500
MINIMUM_TOTAL = 4000


def _version_key(version: str) -> tuple[int, int, int]:
    return tuple(int(component) for component in version.split("."))


def count_prompt_tokens(tokenizer: Tokenizer, system_prompt: str, user_template: str) -> int:
    prompt_text = f"{system_prompt}\n\n{user_template}"
    return len(tokenizer.encode(prompt_text).ids)


def build_report(tokenizer_id: str, revision: str, output_path: Path) -> bool:
    tokenizer = Tokenizer.from_pretrained(tokenizer_id, revision=revision)
    registry = PromptRegistry()
    versions = []
    for prompt_id, version in registry.list_prompts():
        definition = registry.get_prompt(prompt_id, version)
        versions.append(
            {
                "prompt_id": prompt_id,
                "version": version,
                "tokens": count_prompt_tokens(
                    tokenizer, definition.system_prompt, definition.user_template
                ),
            }
        )

    latest: dict[str, dict[str, str | int]] = {}
    for item in versions:
        current = latest.get(item["prompt_id"])
        if current is None or _version_key(str(item["version"])) > _version_key(
            str(current["version"])
        ):
            latest[str(item["prompt_id"])] = item

    current_total = sum(int(item["tokens"]) for item in latest.values())
    every_prompt_meets_minimum = all(
        int(item["tokens"]) >= MINIMUM_PER_PROMPT for item in latest.values()
    )
    report = {
        "tokenizer_id": tokenizer_id,
        "tokenizer_revision": revision,
        "tokenizers_library_version": tokenizers.__version__,
        "counted_text": "system_prompt plus user_template with variable placeholders unexpanded",
        "minimum_tokens_per_current_prompt": MINIMUM_PER_PROMPT,
        "minimum_total_tokens_across_current_prompts": MINIMUM_TOTAL,
        "current_prompts": [latest[prompt_id] for prompt_id in sorted(latest)],
        "current_prompt_total_tokens": current_total,
        "all_prompt_versions": versions,
        "thresholds_met": every_prompt_meets_minimum and current_total >= MINIMUM_TOTAL,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return bool(report["thresholds_met"])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Count registered prompt templates with a Hugging Face model tokenizer."
    )
    parser.add_argument("--tokenizer", default=DEFAULT_TOKENIZER)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("registry") / "prompt_token_counts.json",
    )
    args = parser.parse_args()

    if not build_report(args.tokenizer, args.revision, args.output):
        print(
            "Prompt token thresholds are not met; expand useful task-specific content "
            "and rerun this command."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
