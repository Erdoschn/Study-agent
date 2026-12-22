from core.teaching_validator import TeachingValidator
from core.state import AgentState


def test_normalize_marks_major_error_for_revision():
    result = TeachingValidator._normalize_result({
        "status": "PASS",
        "claims": [{
            "claim": "三阶矩就是偏度",
            "verdict": "ERROR",
            "severity": "major",
            "correction": "三阶中心矩并不等于偏度。",
            "evidence_quote": "三阶矩就是偏度",
        }],
        "summary": "发现概念错误。",
    }, candidate_answer="三阶矩就是偏度")

    assert result["status"] == "REVISE"
    assert len(TeachingValidator.revision_findings(result)) == 1


def test_minor_confirmed_error_triggers_revision():
    result = TeachingValidator._normalize_result({
        "status": "REVISE",
        "claims": [{
            "claim": "计算结果的单位转换错误",
            "verdict": "ERROR",
            "severity": "minor",
            "correction": "按题目要求使用正确单位。",
            "evidence_quote": "计算结果的单位转换错误",
        }],
        "summary": "仅风格/轻微问题。",
    }, candidate_answer="计算结果的单位转换错误")

    assert result["status"] == "REVISE"
    assert TeachingValidator.revision_findings(result) == [{
        "claim": "计算结果的单位转换错误",
        "verdict": "ERROR",
        "severity": "minor",
        "correction": "按题目要求使用正确单位。",
        "evidence_quote": "计算结果的单位转换错误",
    }]


def test_invalid_validator_output_becomes_uncertain():
    result = TeachingValidator._normalize_result(
        TeachingValidator._extract_json("not json")
    )

    assert result["status"] == "UNCERTAIN"
    assert result["claims"] == []


def test_validator_build_prompt_contains_draft_and_context():
    state = AgentState(question="什么是矩母函数")
    state.task_type = "conceptual"
    state.domain = "probability"
    state.evidence = [{
        "source": "textbook",
        "title": "Probability",
        "abstract": "Moment generating functions encode moments.",
        "harness_relevance": "DIRECT",
    }]

    prompt = TeachingValidator._build_prompt(state, "矩母函数是……")

    assert "矩母函数是……" in prompt
    assert "Moment generating functions" in prompt
    assert "conceptual" in prompt
    from config.prompt_config import get_prompt
    assert "evidence_quote" in get_prompt("study_agent.teaching_validator")


def test_validator_without_available_model_is_uncertain_not_pass():
    class Router:
        def select_candidates(self, capability, **kwargs):
            assert capability == "verification"
            return []

    validator = TeachingValidator(Router(), model_factory=object())
    result = validator.validate(AgentState(question="计算电场强度"), "E = 12 N/C")

    assert result["status"] == "UNCERTAIN"
    assert result["attempted"] is False
    assert TeachingValidator.revision_findings(result) == []



def test_unanchored_error_is_downgraded_to_uncertain():
    result = TeachingValidator._normalize_result({
        "status": "REVISE",
        "claims": [{
            "claim": "Subtracting the max eliminates underflow for very negative logits.",
            "verdict": "ERROR",
            "severity": "major",
            "correction": "It prevents overflow, not underflow.",
            "evidence_quote": "Subtracting the max eliminates underflow for very negative logits.",
        }],
    }, candidate_answer=(
        "Subtracting the maximum does not eliminate underflow for very negative "
        "logits; it only prevents overflow."
    ))

    assert result["status"] == "UNCERTAIN"
    assert result["claims"][0]["verdict"] == "UNCERTAIN"
    assert TeachingValidator.revision_findings(result) == []


def test_anchored_error_remains_actionable():
    answer = "The method always eliminates underflow for very negative logits."
    result = TeachingValidator._normalize_result({
        "status": "REVISE",
        "claims": [{
            "claim": "The method always eliminates underflow.",
            "verdict": "ERROR",
            "severity": "major",
            "correction": "It prevents overflow, not underflow.",
            "evidence_quote": "always eliminates underflow for very negative logits",
        }],
    }, candidate_answer=answer)

    assert result["status"] == "REVISE"
    assert len(TeachingValidator.revision_findings(result)) == 1


def test_quote_anchoring_ignores_whitespace_differences():
    result = TeachingValidator._normalize_result({
        "status": "REVISE",
        "claims": [{
            "claim": "Incorrect claim",
            "verdict": "ERROR",
            "severity": "major",
            "correction": "Correct it.",
            "evidence_quote": "subtracting the max   eliminates underflow",
        }],
    }, candidate_answer="The answer says subtracting the max\n eliminates underflow.")

    assert result["status"] == "REVISE"
    assert result["claims"][0]["verdict"] == "ERROR"



def test_unanchored_error_cannot_leave_validator_status_as_pass():
    result = TeachingValidator._normalize_result({
        "status": "PASS",
        "claims": [{
            "claim": "Subtracting the max eliminates underflow.",
            "verdict": "ERROR",
            "severity": "major",
            "correction": "It prevents overflow, not underflow.",
            "evidence_quote": "Subtracting the max eliminates underflow.",
        }],
    }, candidate_answer=(
        "Subtracting the maximum does not eliminate underflow; it prevents overflow."
    ))

    assert result["status"] == "UNCERTAIN"
    assert result["claims"][0]["verdict"] == "UNCERTAIN"



def test_uncertain_claim_prevents_pass_status():
    result = TeachingValidator._normalize_result({
        "status": "PASS",
        "claims": [{
            "claim": "A claim that cannot be checked.",
            "verdict": "UNCERTAIN",
            "severity": "minor",
            "correction": "",
            "evidence_quote": "",
        }],
    }, candidate_answer="A claim that cannot be checked.")

    assert result["status"] == "UNCERTAIN"
