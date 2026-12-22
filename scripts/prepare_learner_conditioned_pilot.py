"""Build auditable generation requests for learner-conditioned pilot v1.

This offline runner does not call a model. It creates one request record per
(item, target profile, condition, replicate), with the exact messages intended
for the generator and metadata kept outside those messages.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any

RUNNER_VERSION = "1.0.0"
PROMPT_VERSION = "learner-conditioned-generation-prompt-v1"
CONDITIONS = ("stateless", "correct_profile", "shuffled_profile")
SYSTEM_PROMPT = (
    "You are an expert tutor. Answer the learner's question accurately and "
    "teach in a way appropriate to the learner context, if one is supplied. "
    "Do not mention hidden evaluation criteria or infer facts not provided. "
    "Be clear, pedagogically useful, and technically precise."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_dataset(path: str | Path) -> tuple[list[dict[str, Any]], str]:
    raw = Path(path).read_bytes()
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON on line {line_no}: {exc}") from exc
        if not isinstance(item, dict):
            raise ValueError(f"Line {line_no}: each item must be a JSON object")
        item_id = item.get("item_id")
        if not isinstance(item_id, str) or not item_id or item_id in seen:
            raise ValueError(f"Line {line_no}: missing or duplicate item_id")
        profile_id = item.get("profile_id")
        profile = item.get("learner_profile")
        if not isinstance(profile_id, str) or not profile_id:
            raise ValueError(f"{item_id}: invalid profile_id")
        if not isinstance(profile, dict) or any(
            not isinstance(profile.get(key), list)
            for key in ("known", "weak", "unknown", "misconceptions")
        ):
            raise ValueError(f"{item_id}: learner_profile must contain four lists")
        for field in ("topic_id", "learning_objective", "question"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"{item_id}: missing non-empty {field}")
        seen.add(item_id)
        items.append(item)
    if not items:
        raise ValueError("Dataset is empty")
    return items, sha256_bytes(raw)


def git_commit(root: Path) -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def build_requests(
    items: list[dict[str, Any]], *, provider: str, model: str,
    temperature: float, top_p: float, max_output_tokens: int,
    reasoning_effort: str, repeats: int, seed: int,
    benchmark_version: str, commit_sha: str | None,
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        grouped[item["topic_id"]].append(item)

    for topic, pair in grouped.items():
        if len(pair) != 2:
            raise ValueError(f"Topic {topic!r} must have exactly two profiles; got {len(pair)}")
        if pair[0]["question"] != pair[1]["question"]:
            raise ValueError(f"Topic {topic!r}: paired questions differ")
        if pair[0]["learning_objective"] != pair[1]["learning_objective"]:
            raise ValueError(f"Topic {topic!r}: paired learning objectives differ")
        if pair[0]["profile_id"] == pair[1]["profile_id"]:
            raise ValueError(f"Topic {topic!r}: profile IDs must be distinct")

    rng = random.Random(seed)
    requests: list[dict[str, Any]] = []
    for item in items:
        pair = grouped[item["topic_id"]]
        other = next(x for x in pair if x["item_id"] != item["item_id"])
        for replicate in range(1, repeats + 1):
            order = list(CONDITIONS)
            rng.shuffle(order)
            for order_index, condition in enumerate(order, 1):
                supplied = None
                if condition == "correct_profile":
                    supplied = item
                elif condition == "shuffled_profile":
                    supplied = other

                user_parts = [
                    f"Learning objective: {item['learning_objective']}",
                    f"Question: {item['question']}",
                ]
                if supplied is not None:
                    profile = supplied["learner_profile"]
                    profile_payload = {
                        "known": profile["known"],
                        "weak": profile["weak"],
                        "unknown": profile["unknown"],
                        "misconceptions": profile["misconceptions"],
                    }
                    user_parts.append(
                        "Learner context (use this to adapt the explanation):\n"
                        + json.dumps(profile_payload, ensure_ascii=False, indent=2)
                    )
                user_parts.append("Provide the teaching response now.")
                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": "\n\n".join(user_parts)},
                ]
                prompt_canonical = json.dumps(messages, ensure_ascii=False, sort_keys=True)
                request_id = f"{item['item_id']}__{condition}__r{replicate}"
                requests.append({
                    "request_id": request_id,
                    "benchmark_version": benchmark_version,
                    "runner_version": RUNNER_VERSION,
                    "prompt_version": PROMPT_VERSION,
                    "item_id": item["item_id"],
                    "topic_id": item["topic_id"],
                    "target_profile_id": item["profile_id"],
                    "condition": condition,
                    "supplied_profile_id": supplied["profile_id"] if supplied else None,
                    "replicate": replicate,
                    "randomized_order": order_index,
                    "randomization_seed": seed,
                    "provider": provider,
                    "model": model,
                    "parameters": {
                        "temperature": temperature,
                        "top_p": top_p,
                        "max_output_tokens": max_output_tokens,
                        "reasoning_effort": reasoning_effort,
                    },
                    "repository_commit": commit_sha,
                    "messages": messages,
                    "prompt_sha256": sha256_bytes(prompt_canonical.encode("utf-8")),
                })
    return requests


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-p", type=float, default=1.0)
    parser.add_argument("--max-output-tokens", type=int, default=1800)
    parser.add_argument("--reasoning-effort", default="not_applicable")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20261222)
    parser.add_argument("--benchmark-version", default="learner-conditioned-pilot-v1")
    parser.add_argument("--commit-sha", default=None)
    args = parser.parse_args()

    if args.repeats < 1 or args.max_output_tokens < 1:
        parser.error("repeats and max-output-tokens must be positive")
    if not 0 <= args.temperature <= 2 or not 0 < args.top_p <= 1:
        parser.error("temperature must be in [0,2] and top-p in (0,1]")
    items, dataset_hash = load_dataset(args.dataset)
    commit = args.commit_sha or git_commit(args.dataset.resolve().parent)
    requests = build_requests(
        items, provider=args.provider, model=args.model,
        temperature=args.temperature, top_p=args.top_p,
        max_output_tokens=args.max_output_tokens,
        reasoning_effort=args.reasoning_effort, repeats=args.repeats,
        seed=args.seed, benchmark_version=args.benchmark_version,
        commit_sha=commit,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as stream:
        for row in requests:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {
        "benchmark_version": args.benchmark_version,
        "runner_version": RUNNER_VERSION,
        "prompt_version": PROMPT_VERSION,
        "dataset_path": str(args.dataset),
        "dataset_sha256": dataset_hash,
        "repository_commit": commit,
        "provider": args.provider,
        "model": args.model,
        "parameters": {
            "temperature": args.temperature,
            "top_p": args.top_p,
            "max_output_tokens": args.max_output_tokens,
            "reasoning_effort": args.reasoning_effort,
        },
        "repeats": args.repeats,
        "randomization_seed": args.seed,
        "request_count": len(requests),
        "conditions": list(CONDITIONS),
        "output_sha256": sha256_bytes(args.output.read_bytes()),
        "note": "Offline request builder only; no model API calls were made.",
    }
    manifest_path = args.output.with_suffix(args.output.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"request_count": len(requests), "dataset_sha256": dataset_hash,
                      "output": str(args.output), "manifest": str(manifest_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
