from __future__ import annotations

from pathlib import Path

import pytest

from core.agent import StudyAgent
from scripts.evaluate_learner_adaptation import (
    _config_for_model,
    load_cases,
    seed_learner_evidence,
)


def test_example_learner_adaptation_cases_are_valid():
    root = Path(__file__).resolve().parents[1]
    cases = load_cases(root / "examples" / "learner_adaptation_cases.example.jsonl")

    assert len(cases) == 2
    assert cases[0]["id"] == "attention-weak-softmax"
    assert cases[0]["learner_evidence"][0]["repetitions"] == 5


def test_case_loader_rejects_duplicate_ids(tmp_path):
    dataset = tmp_path / "duplicate.jsonl"
    dataset.write_text(
        '{"id":"same","question":"first"}\n'
        '{"id":"same","question":"second"}\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="重复 id"):
        load_cases(dataset)


def test_case_loader_rejects_invalid_learner_evidence(tmp_path):
    dataset = tmp_path / "invalid.jsonl"
    dataset.write_text(
        '{"id":"bad","question":"question","learner_evidence":'
        '[{"concept":"attention","correct":"yes"}]}\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="correct 必须是布尔值"):
        load_cases(dataset)


def test_seeded_evidence_changes_teaching_facing_learner_state(tmp_path):
    agent = StudyAgent(
        reasoner=object(),
        teacher=None,
        tool_executor=None,
        knowledge_graph_path=tmp_path / "learner.sqlite3",
    )
    evidence = [
        {
            "concept": "linear algebra",
            "correct": True,
            "difficulty": "postgraduate_plus",
            "confidence": 0.95,
            "repetitions": 5,
        },
        {
            "concept": "softmax",
            "correct": False,
            "difficulty": "undergraduate",
            "confidence": 0.3,
            "repetitions": 3,
        },
    ]

    seed_learner_evidence(agent, evidence)
    learner = agent.learner_state()

    assert "linear algebra" in learner["known_topics"]
    assert "softmax" in learner["weak_topics"]



def test_evaluation_config_is_pinned_to_one_model():
    config = {
        "providers": {"provider-a": {"enabled": True}},
        "models": {
            "gpt-5-mini": {"provider": "provider-a", "enabled": True},
            "other-model": {"provider": "provider-a", "enabled": True},
        },
    }

    pinned = _config_for_model(config, "gpt-5-mini")

    assert list(pinned["models"]) == ["gpt-5-mini"]
    assert list(config["models"]) == ["gpt-5-mini", "other-model"]


def test_evaluation_config_rejects_missing_or_disabled_model():
    config = {
        "models": {
            "gpt-5-mini": {"enabled": False},
        }
    }

    with pytest.raises(ValueError, match="未启用"):
        _config_for_model(config, "gpt-5-mini")
    with pytest.raises(ValueError, match="不在本地"):
        _config_for_model(config, "missing-model")
