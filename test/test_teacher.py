from core.state import AgentState, StudentState
from core.teacher import Teacher


def test_strategy_prioritizes_misconceptions():
    state = AgentState(question="什么是 attention")
    state.student = StudentState(misconceptions=["把 attention 当成固定权重"])

    strategy = Teacher._derive_strategy(state)

    assert strategy["mode"] == "纠错优先"
    assert "纠正" in strategy["focus"]


def test_strategy_uses_known_topics_as_starting_point():
    state = AgentState(question="什么是 attention")
    state.student.known_topics.add("transformer")

    strategy = Teacher._derive_strategy(state)

    assert strategy["mode"] == "建立在已有知识上"


def test_payload_contains_student_state_evidence_and_draft():
    state = AgentState(question="解释 attention", goal="理解 attention")
    state.task_type = "conceptual"
    state.domain = "transformer"
    state.student.known_topics.add("transformer")
    state.evidence = [{"source": "wikipedia", "title": "Attention", "url": "https://example.com"}]
    state.claims = [{"claim": "attention uses Q and K", "verification_status": "MATCHED"}]

    payload = Teacher._build_payload(state, draft_answer="draft")

    assert payload["draft_answer"] == "draft"
    assert payload["student"]["known_topics"] == ["transformer"]
    assert payload["evidence"][0]["title"] == "Attention"
    assert payload["claims"][0]["verification_status"] == "MATCHED"
    assert payload["teaching_strategy"]["mode"] == "建立在已有知识上"


def test_teacher_generates_with_teaching_capability():
    class Model:
        name = "teacher-free"

    class Registry:
        def __init__(self):
            self.success = []
            self.failure = []

        def record_success(self, *args):
            self.success.append(args)

        def record_failure(self, *args):
            self.failure.append(args)

    class Router:
        def __init__(self):
            self.registry = Registry()

        def select_candidates(self, capability, **kwargs):
            assert capability == "teaching"
            return [Model()]

    class Client:
        def generate(self, system_prompt, user_prompt, json_mode=False):
            assert "teaching_strategy" in user_prompt
            assert json_mode is False
            return "这是教学回答。"

    class Factory:
        def create(self, model):
            return Client()

    router = Router()
    teacher = Teacher(router, Factory(), validate_teaching=False)
    state = AgentState(question="解释 attention")

    result = teacher.generate(state, draft_answer="原始草稿")

    assert result == "这是教学回答。"
    assert router.registry.success == [("teacher-free", "teaching")]
    assert state.metrics["teaching_model"] == "teacher-free"
    assert state.metrics["teaching_effort"] is None


def test_teacher_falls_back_across_failed_models():
    class Model:
        def __init__(self, name):
            self.name = name

    class Registry:
        def __init__(self):
            self.events = []

        def record_success(self, *args):
            self.events.append(("success", *args))

        def record_failure(self, *args):
            self.events.append(("failure", *args))

    class Router:
        def __init__(self):
            self.registry = Registry()

        def select_candidates(self, capability, **kwargs):
            assert capability == "teaching"
            return [Model("broken"), Model("working")]

    class Client:
        def __init__(self, model):
            self.model = model

        def generate(self, system_prompt, user_prompt, json_mode=False):
            if self.model.name == "broken":
                raise RuntimeError("temporary failure")
            return "fallback teaching answer"

    class Factory:
        def create(self, model):
            return Client(model)

    router = Router()
    teacher = Teacher(router, Factory(), validate_teaching=False)
    state = AgentState(question="解释 attention")

    assert teacher.generate(state) == "fallback teaching answer"
    assert router.registry.events == [
        ("failure", "broken", "teaching"),
        ("success", "working", "teaching"),
    ]


def test_legacy_teacher_adapter_can_be_detected():
    class LegacyTeacher:
        def generate(self, state):
            return "legacy"

    class ModernTeacher:
        def generate(self, state, draft_answer=None):
            return "modern"

    assert Teacher.supports_draft_answer(LegacyTeacher()) is False
    assert Teacher.supports_draft_answer(ModernTeacher()) is True



def test_teacher_payload_compacts_search_observations():
    from core.tool_loop import SearchObservation

    state = AgentState(question="attention")
    state.steps = [
        type("Step", (), {
            "step_id": 1,
            "action": "SEARCH",
            "model": "fake",
            "tool": "search",
            "reasoning_summary": "search",
            "observation": SearchObservation(
                [{
                    "source": "wikipedia",
                    "title": "Attention",
                    "identifier": "1",
                    "abstract": "x" * 1000,
                    "harness_relevance": "DIRECT",
                    "harness_recency": "UNKNOWN",
                }] * 20,
                {"status": "COVERED", "relevant_count": 20, "uncovered_terms": []},
            ),
            "success": True,
            "error": "",
        })
    ]

    payload = Teacher._build_payload(state)
    observation = payload["steps"][0]["observation"]
    assert len(observation["results"]) == 8
    assert len(observation["results"][0]["abstract"]) == 500
    assert observation["coverage"]["status"] == "COVERED"



def test_teacher_only_receives_verified_current_claims():
    from core.state import AgentStep

    state = AgentState(question="attention")
    state.claims = [{"claim": "current claim"}]
    state.steps = [
        AgentStep(
            step_id=1,
            action="VERIFY",
            observation={
                "claim": "old claim",
                "verification_status": "MATCHED",
                "matched_evidence": [0],
            },
            success=True,
        ),
        AgentStep(
            step_id=2,
            action="VERIFY",
            observation={
                "claim": "current claim",
                "verification_status": "MATCHED",
                "matched_evidence": [0],
            },
            success=True,
        ),
    ]

    payload = Teacher._build_payload(state)
    assert payload["verified_claims"] == ["current claim"]


def test_strategy_prioritizes_new_learning_before_known_topics():
    state = AgentState(question="attention")
    state.student.learning_topics.add("attention")
    state.student.known_topics.add("transformer")
    strategy = Teacher._derive_strategy(state)
    assert strategy["mode"] == "新知巩固"



def test_teacher_recognizes_harness_verified_claim_with_normalized_text():
    from core.state import AgentState, AgentStep

    state = AgentState(question="attention")
    state.claims = [{"claim": "Attention mechanism"}]
    state.steps = [
        AgentStep(
            step_id=1,
            action="VERIFY",
            success=True,
            observation={
                "claim": "attention mechanism",
                "verification_status": "MATCHED",
            },
        )
    ]

    assert Teacher._verified_claims(state) == ["attention mechanism"]



def test_teacher_revises_only_when_validator_finds_major_error():
    class Model:
        name = "teacher-model"
        reasoning_effort_param = None

    class Registry:
        def record_success(self, *args):
            pass

        def record_failure(self, *args, **kwargs):
            pass

    class Router:
        def __init__(self):
            self.registry = Registry()

        def select_candidates(self, capability, **kwargs):
            assert capability == "teaching"
            return [Model()]

    class Client:
        def __init__(self):
            self.calls = 0

        def generate(self, system_prompt, user_prompt, json_mode=False):
            self.calls += 1
            if self.calls == 1:
                return "三阶矩就是偏度。"
            assert "validator_findings" in user_prompt
            return "严格来说，三阶中心矩与偏度有关，但二者并不相等。"

    class Factory:
        def __init__(self):
            self.client = Client()

        def create(self, model):
            return self.client

    class FakeValidator:
        def validate(self, state, draft_answer):
            return {
                "status": "REVISE",
                "claims": [{
                    "claim": "三阶矩就是偏度",
                    "verdict": "ERROR",
                    "severity": "major",
                    "correction": "三阶中心矩与偏度并不相等。",
                }],
                "summary": "发现概念等价压缩错误。",
                "attempted": True,
                "attempts": 1,
                "model": "validator",
                "effort": "high",
            }

        @staticmethod
        def revision_findings(result):
            return [
                item for item in result["claims"]
                if item["verdict"] == "ERROR" and item["severity"] == "major"
            ]

    router = Router()
    factory = Factory()
    teacher = Teacher(router, factory, validate_teaching=True)
    teacher.teaching_validator = FakeValidator()
    state = AgentState(question="解释矩")
    state.task_type = "conceptual"

    result = teacher.generate(state)

    assert "不相等" in result
    assert state.metrics["teaching_validation_status"] == "REVISE"
    assert state.metrics["teaching_validation_major_errors"] == 1
    assert state.metrics["teaching_revision"] is True



def test_unavailable_validator_does_not_mark_teacher_answer_verified():
    class Model:
        name = "teacher-model"

    class Registry:
        def record_success(self, *args):
            pass

        def record_failure(self, *args, **kwargs):
            pass

    class Router:
        registry = Registry()

        def select_candidates(self, capability, **kwargs):
            if capability == "teaching":
                return [Model()]
            assert capability == "verification"
            return []

    class Client:
        def generate(self, system_prompt, user_prompt, json_mode=False):
            return "教学草稿答案"

    class Factory:
        def create(self, model):
            return Client()

    teacher = Teacher(Router(), Factory(), validate_teaching=True)
    state = AgentState(question="解释电场强度")

    answer = teacher.generate(state, draft_answer="Reasoner 草稿")

    assert "教学草稿答案" in answer
    assert "【答案校验提示】" in answer
    assert "未能确认答案完全正确" in answer
    assert state.metrics["teaching_validation_status"] == "UNCERTAIN"
    assert state.metrics["teaching_answer_verified"] is False
