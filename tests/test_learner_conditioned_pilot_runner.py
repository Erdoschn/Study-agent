from __future__ import annotations

import json

import pytest

from scripts.prepare_learner_conditioned_pilot import build_requests


def _items():
    items = []
    for topic in ("softmax", "probability", "python", "sql"):
        for suffix in ("a", "b"):
            item_id = f"{topic}-{suffix}"
            items.append({
                "item_id": item_id,
                "topic_id": topic,
                "profile_id": item_id,
                "learning_objective": f"Objective for {topic}",
                "question": f"Question for {topic}",
                "prerequisites": ["SECRET PREREQUISITE"],
                "correctness_criteria": ["SECRET CRITERION"],
                "expected_teaching_behaviors": ["SECRET BEHAVIOR"],
                "learner_profile": {
                    "known": [f"known-{suffix}"],
                    "weak": [f"weak-{suffix}"],
                    "unknown": [],
                    "misconceptions": [f"misconception-{suffix}"],
                },
            })
    return items


def _build(items=None):
    return build_requests(
        items or _items(),
        provider="test-provider",
        model="test-model",
        temperature=0.2,
        top_p=1.0,
        max_output_tokens=1800,
        reasoning_effort="medium",
        repeats=2,
        seed=42,
        benchmark_version="test-v1",
        commit_sha="abc123",
    )


def test_generates_48_requests_and_all_three_conditions():
    rows = _build()
    assert len(rows) == 48
    assert {row["condition"] for row in rows} == {
        "stateless", "correct_profile", "shuffled_profile"
    }
    assert len({row["request_id"] for row in rows}) == 48


def test_hidden_metadata_is_not_in_generator_messages():
    for row in _build():
        serialized = json.dumps(row["messages"])
        for secret in ("SECRET PREREQUISITE", "SECRET CRITERION", "SECRET BEHAVIOR"):
            assert secret not in serialized
        assert row["target_profile_id"] not in serialized


def test_profile_assignment_matches_condition():
    for row in _build():
        if row["condition"] == "stateless":
            assert row["supplied_profile_id"] is None
            assert "Learner context" not in json.dumps(row["messages"])
        elif row["condition"] == "correct_profile":
            assert row["supplied_profile_id"] == row["target_profile_id"]
        else:
            assert row["supplied_profile_id"] != row["target_profile_id"]


def test_randomization_and_prompt_hash_are_reproducible():
    first, second = _build(), _build()
    projection = lambda rows: [
        (r["request_id"], r["randomized_order"], r["prompt_sha256"]) for r in rows
    ]
    assert projection(first) == projection(second)


def test_rejects_paired_question_mismatch():
    items = _items()
    items[1]["question"] = "Different question"
    with pytest.raises(ValueError, match="questions differ"):
        _build(items)
