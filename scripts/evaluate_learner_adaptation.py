"""Compare stateless and learner-aware Study Agent outputs on matched cases.

This is an exploratory output-comparison harness. It does not automatically
score pedagogical quality and does not establish learning gains with students.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
for import_root in (PROJECT_ROOT, PROJECT_ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from config.loader import load_config
from core.teacher import Teacher
from study_agent.bootstrap import build_agent


CONDITIONS = ("stateless", "learner_aware")
MAX_STEPS = 15


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    """Load and validate a JSONL dataset of questions and synthetic learner evidence."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"找不到评估数据集：{source}")

    cases: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for line_number, raw in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{source}:{line_number} 不是有效 JSON：{exc}") from exc
        if not isinstance(item, dict):
            raise ValueError(f"{source}:{line_number} 顶层必须是 JSON 对象。")

        case_id = str(item.get("id", "")).strip()
        question = str(item.get("question", "")).strip()
        if not case_id:
            raise ValueError(f"{source}:{line_number} 缺少非空 id。")
        if case_id in seen_ids:
            raise ValueError(f"{source}:{line_number} 出现重复 id：{case_id}")
        if not question:
            raise ValueError(f"{source}:{line_number} 缺少非空 question。")

        evidence = item.get("learner_evidence", [])
        if not isinstance(evidence, list):
            raise ValueError(f"{source}:{line_number} learner_evidence 必须是列表。")
        for index, record in enumerate(evidence, 1):
            if not isinstance(record, dict):
                raise ValueError(
                    f"{source}:{line_number} learner_evidence 第 {index} 项必须是对象。"
                )
            concept = str(record.get("concept", "")).strip()
            if not concept:
                raise ValueError(
                    f"{source}:{line_number} learner_evidence 第 {index} 项缺少 concept。"
                )
            if not isinstance(record.get("correct"), bool):
                raise ValueError(
                    f"{source}:{line_number} learner_evidence 第 {index} 项的 correct 必须是布尔值。"
                )
            difficulty = record.get("difficulty", "graduate")
            if isinstance(difficulty, bool) or not isinstance(difficulty, (str, int, float)):
                raise ValueError(
                    f"{source}:{line_number} learner_evidence 第 {index} 项的 difficulty 类型无效。"
                )
            repetitions = record.get("repetitions", 1)
            if isinstance(repetitions, bool) or not isinstance(repetitions, int) or not 1 <= repetitions <= 20:
                raise ValueError(
                    f"{source}:{line_number} learner_evidence 第 {index} 项的 repetitions 必须为 1 到 20 的整数。"
                )
            confidence = record.get("confidence")
            if confidence is not None:
                if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not math.isfinite(float(confidence)):
                    raise ValueError(
                        f"{source}:{line_number} learner_evidence 第 {index} 項的 confidence 必须是有限数值。"
                    )
                if not 0.0 <= float(confidence) <= 1.0:
                    raise ValueError(
                        f"{source}:{line_number} learner_evidence 第 {index} 项的 confidence 必须在 0 到 1 之间。"
                    )

        cases.append({
            "id": case_id,
            "question": question,
            "learner_evidence": evidence,
        })
        seen_ids.add(case_id)

    if not cases:
        raise ValueError(f"评估数据集为空：{source}")
    return cases


def seed_learner_evidence(agent: Any, evidence: list[dict[str, Any]]) -> None:
    """Seed a fresh graph using explicit, synthetic assessment records."""
    for record in evidence:
        concept = str(record["concept"]).strip()
        for _ in range(int(record.get("repetitions", 1))):
            agent.knowledge_graph.record_assessment(
                [concept],
                bool(record["correct"]),
                confidence=record.get("confidence"),
                difficulty=record.get("difficulty", "graduate"),
                primary_concept=concept,
            )


def _task_analysis_summary(analysis: Any) -> dict[str, Any] | None:
    if analysis is None:
        return None
    fields = (
        "task_type", "domain", "goal", "difficulty", "required_tools",
        "external_facts_needed", "model_name", "reasoning_effort",
    )
    return {
        field: getattr(analysis, field)
        for field in fields
        if hasattr(analysis, field)
    }


def _config_for_model(config: dict[str, Any], model_name: str) -> dict[str, Any]:
    """Return an isolated config containing exactly one explicitly selected model."""
    pinned = copy.deepcopy(config)
    models = pinned.get("models")
    if not isinstance(models, dict) or model_name not in models:
        available = sorted(models) if isinstance(models, dict) else []
        raise ValueError(
            f"固定模型 {model_name!r} 不在本地 models 配置中；可用配置项：{available}"
        )
    model = models[model_name]
    if not isinstance(model, dict) or not model.get("enabled", False):
        raise ValueError(f"固定模型未启用或配置无效：{model_name}")
    pinned["models"] = {model_name: model}
    return pinned


def run_condition(
    config: dict[str, Any],
    case: dict[str, Any],
    condition: str,
    *,
    model_name: str,
    allow_paid: bool,
) -> dict[str, Any]:
    if condition not in CONDITIONS:
        raise ValueError(f"未知评估条件：{condition}")

    with TemporaryDirectory(prefix="study-agent-learner-eval-") as workspace:
        graph_path = Path(workspace) / "learner.sqlite3"
        agent = build_agent(
            _config_for_model(config, model_name),
            allow_paid=allow_paid,
            knowledge_graph_path=graph_path,
        )
        # Keep the comparison bounded even though the shared composition root
        # leaves max_steps unset for general application callers.
        agent.max_steps = MAX_STEPS

        if condition == "learner_aware":
            seed_learner_evidence(agent, case["learner_evidence"])

        # Synchronize the graph before TaskAnalyzer runs; otherwise its first
        # request would see the default StudentState rather than seeded evidence.
        learner_before = agent.learner_state()
        started = time.perf_counter()
        state = agent.run(case["question"])
        wall_ms = round((time.perf_counter() - started) * 1000, 2)

        analysis = getattr(state, "task_analysis", None)
        strategy = Teacher._derive_strategy(state)
        steps = list(getattr(state, "steps", []) or [])
        metrics = getattr(state, "metrics", {}) or {}

        return {
            "case_id": case["id"],
            "condition": condition,
            "fixed_model": model_name,
            "question": case["question"],
            "learner_state_before": learner_before,
            "task_analysis": _task_analysis_summary(analysis),
            "teaching_strategy": strategy,
            "finished": bool(getattr(state, "finished", False)),
            "error_reported": bool(getattr(state, "error", None)),
            "answer": getattr(state, "final_answer", None),
            "step_count": len(steps),
            "evidence_count": len(getattr(state, "evidence", []) or []),
            "actions": [
                {
                    "action": getattr(step, "action", None),
                    "tool": getattr(step, "tool", None),
                    "model": getattr(step, "model", None),
                    "success": bool(getattr(step, "success", False)),
                }
                for step in steps
            ],
            "metrics": {
                key: metrics.get(key)
                for key in (
                    "task_analysis_ms",
                    "execution_ms",
                    "total_ms",
                    "reasoner_steps",
                    "tool_calls",
                    "route_fallback",
                    "teaching_model",
                    "teaching_effort",
                    "teaching_validation_status",
                    "teaching_validation_model",
                    "teaching_validation_effort",
                    "teaching_validation_major_errors",
                    "teaching_validation_initial_confirmed_errors",
                    "teaching_validation_confirmed_errors",
                    "teaching_revision_errors_remaining",
                    "teaching_revision_verified",
                    "teaching_answer_verified",
                )
                if key in metrics
            },
            "wall_ms": wall_ms,
        }


def run_evaluation(
    dataset: str | Path,
    output: str | Path,
    *,
    model_name: str,
    repeats: int = 1,
    allow_paid: bool = False,
) -> int:
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError("repeats 必须是大于等于 1 的整数。")

    cases = load_cases(dataset)
    # Do not refresh provider catalogs during an experiment: use the locally
    # configured, enabled model list so both conditions share the same setup.
    config = load_config(refresh_remote_models=False)
    output_path = Path(output).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with output_path.open("w", encoding="utf-8") as stream:
        for repeat in range(1, repeats + 1):
            for case_index, case in enumerate(cases):
                order = CONDITIONS if (case_index + repeat) % 2 == 0 else tuple(reversed(CONDITIONS))
                for condition in order:
                    row = run_condition(
                        config, case, condition,
                        model_name=model_name,
                        allow_paid=allow_paid,
                    )
                    row["replicate"] = repeat
                    row["order_in_pair"] = 1 if condition == order[0] else 2
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                    stream.flush()
                    count += 1
                    print(
                        f"[learner-eval] case={case['id']} replicate={repeat} "
                        f"condition={condition} finished={row['finished']} "
                        f"steps={row['step_count']}",
                        flush=True,
                    )

    print(f"[learner-eval] wrote {count} rows -> {output_path}", flush=True)
    return count


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare stateless and learner-aware Study Agent outputs."
    )
    parser.add_argument("dataset", help="JSONL cases with question and learner_evidence fields.")
    parser.add_argument("--output", required=True, help="Output JSONL path.")
    parser.add_argument(
        "--model",
        required=True,
        help="Exact model key from config/providers.json; every role is restricted to this model.",
    )
    parser.add_argument("--repeats", type=int, default=1, help="Runs per case and condition (default: 1).")
    parser.add_argument(
        "--allow-paid",
        action="store_true",
        help="Allow explicitly configured paid models; disabled by default.",
    )
    args = parser.parse_args()
    run_evaluation(
        args.dataset,
        args.output,
        model_name=args.model,
        repeats=args.repeats,
        allow_paid=args.allow_paid,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
