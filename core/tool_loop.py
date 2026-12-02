from typing import Any, Callable

from .__debug__ import debug
from .state import AgentStep
from .reasoner import ReasoningDecision
from .evidence import EvidenceEngine, EvidenceStore
from .goal import GoalMatcher
from .search_strategy import SearchStrategy
from .context_management import current_context


class ToolSpec:
    """Harness 中注册给 LLM 的工具定义。"""

    def __init__(self, name: str, description: str, parameters: dict[str, Any], handler: Callable[..., Any] | None = None):
        self.name = name
        self.description = description
        self.parameters = parameters
        self.handler = handler


class SearchObservation(list):
    """List-compatible search observation with dict-style metadata for the Harness."""

    def __init__(self, results, coverage, search_strategy=None):
        super().__init__(results)
        self.coverage = coverage
        self.search_strategy = search_strategy

    def get(self, key, default=None):
        if key == "results":
            return list(self)
        if key == "coverage":
            return self.coverage
        if key == "search_strategy":
            return self.search_strategy if self.search_strategy is not None else default
        return default

    def __getitem__(self, key):
        if isinstance(key, str):
            if key == "results":
                return list(self)
            if key == "coverage":
                return self.coverage
            if key == "search_strategy":
                return self.search_strategy
            raise KeyError(key)
        return super().__getitem__(key)


class ToolExecutor:
    """Tool harness: LLM 只提出 action，且仅允许受控的学习工具。"""

    # Hard allow-list: the Agent can never expose shell, code execution, or
    # filesystem mutation tools. ``calculate`` is a restricted arithmetic AST
    # evaluator, not a general-purpose Python/code execution interface.
    ALLOWED_TOOL_NAMES = frozenset({
        "search", "calculate", "assess", "verify",
        "workspace_list", "workspace_read", "workspace_write", "workspace_mkdir",
    })
    FORBIDDEN_TOOL_PREFIXES = ("file", "fs", "shell", "exec", "code", "python", "command", "os")
    FORBIDDEN_TOOL_NAMES = frozenset({
        "delete", "delete_file", "remove", "remove_file", "write_file", "move_file",
        "copy_file", "shell", "exec", "execute_code", "run_code", "python",
        "python_exec", "bash", "powershell", "command", "run_command",
    })

    DEFAULT_SEARCH_RESULTS = 15
    MAX_CALCULATE_EXPRESSION_LENGTH = 200
    MAX_CALCULATE_AST_DEPTH = 32
    MAX_CALCULATE_LITERAL_DIGITS = 100
    MAX_CALCULATE_POWER_EXPONENT = 1000

    def __init__(self, search_router=None, evidence_engine=None):
        self.search_router = search_router
        self.evidence_engine = evidence_engine or EvidenceEngine()
        self._tools: dict[str, tuple[ToolSpec, Callable[..., Any]]] = {}
        self.register(
            ToolSpec(
                "search",
                "Search configured knowledge sources and return normalized evidence.",
                {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "source": {"type": "string", "description": "Optional explicit source."},
                        "categories": {"type": "array", "items": {"type": "string"}},
                        "max_results": {"type": "integer"},
                        "sort_by": {"type": "string", "enum": ["relevance", "submittedDate"]},
                        "sort_order": {"type": "string", "enum": ["ascending", "descending"]},
                    },
                    "required": ["query"],
                },
                self._search,
            )
        )
        self.register(
            ToolSpec(
                "calculate",
                "Safely evaluate an arithmetic expression.",
                {
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                    "required": ["expression"],
                },
                self._calculate,
            )
        )
        self.register(
            ToolSpec(
                "assess",
                "Create a scorable assessment and store it as pending for the student.",
                {
                    "type": "object",
                    "properties": {
                        "concepts": {"type": "array", "items": {"type": "string"}},
                        "primary_concept": {"type": "string"},
                        "relations": {"type": "array"},
                        "difficulty": {"type": "string", "enum": ["basic", "undergraduate", "graduate", "postgraduate", "postgraduate_plus"]},
                        "question_type": {"type": "string"},
                        "question": {"type": "string"},
                        "expected_answer": {"type": "string"},
                        "rubric": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["concepts", "question", "expected_answer"],
                },
                self._assess,
            )
        )
        self.register(
            ToolSpec(
                "verify",
                "Review a claim against current state evidence. Caller-supplied evidence is ignored inside the agent loop.",
                {
                    "type": "object",
                    "properties": {
                        "claim": {"type": "string"},
                        "evidence": {"type": "array"},
                    },
                    "required": ["claim"],
                },
                self._verify,
            )
        )
        self.register(
            ToolSpec(
                "workspace_list",
                "List files and folders in the current conversation workspace. The path must be relative; use '.' for the workspace root.",
                {"type": "object", "properties": {"path": {"type": "string"}}, "required": []},
                self._workspace_list,
            )
        )
        self.register(
            ToolSpec(
                "workspace_read",
                "Read a text file or extract text from a PDF, DOCX, XLSX, or PPTX file inside the current conversation workspace. Use a relative path. Large files are returned in chunks; continue with the returned next_offset.",
                {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "offset": {"type": "integer", "minimum": 0},
                        "max_chars": {"type": "integer", "minimum": 1, "maximum": 12000},
                    },
                    "required": ["path"],
                },
                self._workspace_read,
            )
        )
        self.register(
            ToolSpec(
                "workspace_write",
                "Create or overwrite a text file inside the current conversation workspace. Use a relative path; create the parent directory first with workspace_mkdir. Save generated courseware and study notes under outputs/ by default.",
                {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                },
                self._workspace_write,
            )
        )
        self.register(
            ToolSpec(
                "workspace_mkdir",
                "Create a directory inside the current conversation workspace. The path must be relative.",
                {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
                self._workspace_mkdir,
            )
        )

    def register(self, spec: ToolSpec, handler: Callable[..., Any] | None = None) -> None:
        normalized_name = str(spec.name or "").strip().lower()
        if normalized_name not in self.ALLOWED_TOOL_NAMES:
            raise PermissionError(
                f"安全策略禁止注册工具：{spec.name!r}。Agent 只允许使用："
                + ", ".join(sorted(self.ALLOWED_TOOL_NAMES))
            )
        if normalized_name in self.FORBIDDEN_TOOL_NAMES or any(
            normalized_name.startswith(prefix) for prefix in self.FORBIDDEN_TOOL_PREFIXES
        ):
            raise PermissionError(f"安全策略禁止工具：{spec.name!r}")
        handler = handler or spec.handler
        if handler is None:
            raise ValueError("register 需要 handler。")
        self._tools[spec.name] = (spec, handler)

    def tool_specs(self) -> list[dict[str, Any]]:
        context = current_context()
        workspace_enabled = bool(context and context.workspace_root)
        return [
            {"name": spec.name, "description": spec.description, "parameters": spec.parameters}
            for spec, _ in self._tools.values()
            if workspace_enabled or not spec.name.startswith("workspace_")
        ]

    @staticmethod
    def audit_arguments(tool: str, arguments: Any) -> dict[str, Any]:
        """Keep sensitive or large file contents out of logs and reasoning history."""
        if not isinstance(arguments, dict):
            return {"invalid_arguments_type": type(arguments).__name__}
        safe = dict(arguments)
        if tool == "workspace_write" and "content" in safe:
            import hashlib
            content = safe.pop("content")
            if isinstance(content, str):
                safe["content_sha256"] = hashlib.sha256(content.encode("utf-8")).hexdigest()
                safe["content_characters"] = len(content)
            else:
                safe["content_sha256"] = ""
                safe["content_characters"] = 0
        return safe

    def execute(self, tool: str, arguments: dict[str, Any], state=None) -> Any:
        debug.log("ToolExecutor", f"EXECUTE → {tool}")
        debug.log("ToolExecutor", f"ARGS → {self.audit_arguments(tool, arguments)}")
        if not isinstance(arguments, dict):
            raise ValueError("工具参数必须是 JSON 对象。")
        entry = self._tools.get(tool)
        if entry is None:
            raise ValueError(f"未知工具：{tool}")
        _, handler = entry
        if tool in {"search", "verify", "assess"} or tool.startswith("workspace_"):
            return handler(arguments, state)
        return handler(arguments)

    def _workspace_list(self, arguments, state=None):
        from .workspace import list_workspace
        return list_workspace(arguments, state)

    def _workspace_read(self, arguments, state=None):
        from .workspace import read_workspace_file
        return read_workspace_file(arguments, state)

    def _workspace_write(self, arguments, state=None):
        from .workspace import write_workspace_file
        return write_workspace_file(arguments, state)

    def _workspace_mkdir(self, arguments, state=None):
        from .workspace import make_workspace_directory
        return make_workspace_directory(arguments, state)

    def _search(self, arguments, state=None):
        from tools.search import SearchQuery

        # Validate caller arguments before checking runtime dependencies so
        # malformed tool calls fail deterministically even in unit tests or
        # isolated harnesses without a configured SearchRouter.
        query_text = str(arguments.get("query", "")).strip()
        if not query_text:
            raise ValueError("search 缺少 query。")
        explicit_source = str(arguments.get("source", "")).strip().lower()
        source = explicit_source or "auto"
        preferences = []
        categories = arguments.get("categories", [])
        if not isinstance(categories, list):
            categories = []
        try:
            requested_max_results = int(arguments.get("max_results", self.DEFAULT_SEARCH_RESULTS))
        except (TypeError, ValueError) as exc:
            raise ValueError("search max_results 必须是整数。") from exc
        if not 1 <= requested_max_results <= 50:
            raise ValueError("search max_results 必须在 1~50 之间。")
        # The Reasoner often emits a conservative value such as 5. Keep the
        # Harness default as a real floor for agent searches so weak ranking
        # does not starve the evidence pool. Providers still cap at their own
        # supported maximum.
        max_results = max(requested_max_results, self.DEFAULT_SEARCH_RESULTS)
        if max_results != requested_max_results:
            debug.log(
                "ToolExecutor",
                f"SEARCH RESULT FLOOR → requested={requested_max_results}, using={max_results}",
            )

        sort_by = str(
            arguments.get("sort_by", "")
        ).strip() or str(getattr(state, "search_sort_by", "relevance"))
        if sort_by not in {"relevance", "submittedDate"}:
            raise ValueError("search sort_by 只支持 relevance 或 submittedDate。")
        sort_order = str(arguments.get("sort_order", "descending")).strip().lower()
        if sort_order not in {"ascending", "descending"}:
            raise ValueError("search sort_order 只支持 ascending 或 descending。")

        if self.search_router is None:
            raise RuntimeError("SearchRouter 尚未配置。")
        if source != "auto":
            available = {str(x).strip().lower() for x in self.search_router.available_sources()}
            if source not in available:
                names = ", ".join(sorted(available))
                raise ValueError(f"未知搜索源：{source}。可用搜索源：{names}")

        query = SearchQuery(
            query=query_text,
            source=source,
            source_preferences=preferences,
            categories=[str(x) for x in categories],
            max_results=max_results,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        results = self.search_router.search(query)
        raw = [
            {
                "source": item.source, "source_type": item.source_type, "title": item.title,
                "url": item.url, "abstract": item.abstract, "authors": item.authors,
                "published": item.published, "updated": item.updated, "identifier": item.identifier,
            }
            for item in results
        ]
        normalized = self.evidence_engine.normalize(query.query, raw)
        coverage = self.evidence_engine.coverage(query.query, normalized)
        debug.log(
            "ToolExecutor",
            f"SEARCH RESULT → source={source} raw={len(raw)} unique={len(normalized)} coverage={coverage['status']}",
        )
        return SearchObservation(normalized, coverage)

    def _calculate(self, arguments):
        expression = str(arguments.get("expression", "")).strip()
        if not expression:
            raise ValueError("calculate 缺少 expression。")
        if len(expression) > self.MAX_CALCULATE_EXPRESSION_LENGTH:
            raise ValueError(
                f"calculate 表达式过长，最多允许 {self.MAX_CALCULATE_EXPRESSION_LENGTH} 个字符。"
            )
        result = self._safe_calculate(expression)
        if isinstance(result, float) and not __import__("math").isfinite(result):
            raise ValueError("calculate 结果不是有限数值。")
        if isinstance(result, int):
            result_size = max(1, int(result.bit_length() * 0.30103) + 1)
        else:
            result_size = len(str(result))
        debug.log(
            "ToolExecutor",
            f"CALCULATE → expression={expression!r}, result_type={type(result).__name__}, result_size≈{result_size}",
        )
        return result

    def _assess(self, arguments, state=None):
        from .knowledge_graph import normalize_difficulty
        concepts = arguments.get("concepts", [])
        question = str(arguments.get("question", "")).strip()
        if not isinstance(concepts, list) or not concepts or not question:
            raise ValueError("assess 需要 concepts 和 question。")
        clean_concepts = [str(x).strip() for x in concepts if str(x).strip()][:8]
        if not clean_concepts:
            raise ValueError("assessment 至少需要一个非空 concept。")
        primary_concept = str(arguments.get("primary_concept", "")).strip() or clean_concepts[0]
        if primary_concept not in clean_concepts:
            primary_concept = clean_concepts[0]
        expected_answer = str(arguments.get("expected_answer", "")).strip()
        if not clean_concepts:
            raise ValueError("assess 至少需要一个非空 concept。")
        if not expected_answer:
            raise ValueError("assess 必须提供 expected_answer，否则无法评分。")
        from .knowledge_graph import RELATIONS
        raw_relations = arguments.get("relations", [])
        relations = []
        if isinstance(raw_relations, list):
            for relation in raw_relations[:8]:
                if not isinstance(relation, (list, tuple)) or len(relation) != 3:
                    continue
                source, target, rel = (str(x).strip() for x in relation)
                if source and target and rel in RELATIONS:
                    relations.append([source, target, rel])
        level, score = normalize_difficulty(arguments.get("difficulty", "graduate"))
        rubric = arguments.get("rubric", [])
        pending = {
            "concepts": clean_concepts,
            "primary_concept": primary_concept,
            "supporting_concepts": [x for x in clean_concepts if x != primary_concept],
            "relations": relations,
            "difficulty": score,
            "difficulty_level": level,
            "question_type": str(arguments.get("question_type", "open_ended")),
            "question": question,
            "expected_answer": expected_answer,
            "rubric": [str(x).strip() for x in rubric if str(x).strip()][:8] if isinstance(rubric, list) else [],
        }
        if state is not None:
            state.pending_assessment = pending
        return {"status": "ASSESSMENT_PENDING", "assessment": pending}

    def _verify(self, arguments, state=None):
        claim = str(arguments.get("claim", "")).strip()
        if state is not None:
            evidence = list(getattr(state, "evidence", []) or [])
            if "evidence" in arguments:
                debug.log(
                    "ToolExecutor",
                    "VERIFY → ignored caller-supplied evidence; using state evidence only",
                )
        else:
            evidence = arguments.get("evidence", [])
        if not isinstance(evidence, list):
            evidence = []
        result = self.evidence_engine.verify(claim, evidence)
        debug.log(
            "ToolExecutor",
            f"VERIFY → claim={claim!r}, evidence_count={len(evidence)}, status={result.get('verification_status')}",
        )
        return result

    @classmethod
    def _safe_calculate(cls, expression):
        import ast
        import operator
        operators = {
            ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
            ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg,
            ast.UAdd: operator.pos,
        }

        def evaluate(node, depth=0):
            if depth > cls.MAX_CALCULATE_AST_DEPTH:
                raise ValueError("calculate 表达式嵌套过深。")
            if isinstance(node, ast.Constant):
                if isinstance(node.value, bool):
                    raise ValueError("只允许整数或浮点数，不允许布尔值。")
                if isinstance(node.value, int):
                    if len(str(abs(node.value))) > cls.MAX_CALCULATE_LITERAL_DIGITS:
                        raise ValueError("calculate 数字字面量过大。")
                    return node.value
                if isinstance(node.value, float):
                    return node.value
                raise ValueError("只允许数字常量。")
            if isinstance(node, ast.UnaryOp):
                fn = operators.get(type(node.op))
                if fn is None:
                    raise ValueError("不支持的运算符。")
                return fn(evaluate(node.operand, depth + 1))
            if isinstance(node, ast.BinOp):
                fn = operators.get(type(node.op))
                if fn is None:
                    raise ValueError("不支持的运算符。")
                left = evaluate(node.left, depth + 1)
                right = evaluate(node.right, depth + 1)
                if isinstance(node.op, ast.Pow):
                    if not isinstance(right, (int, float)) or abs(right) > cls.MAX_CALCULATE_POWER_EXPONENT:
                        raise ValueError(
                            f"幂运算指数过大，绝对值最多允许 {cls.MAX_CALCULATE_POWER_EXPONENT}。"
                        )
                return fn(left, right)
            raise ValueError("表达式包含不允许的内容。")

        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise ValueError(f"calculate 表达式语法错误：{exc.msg}") from exc
        return evaluate(tree.body)



class AgentToolLoop:
    """真正的 LLM ↔ Harness 闭环：Decide → Act → Observe → Decide。"""

    def __init__(
        self,
        reasoner,
        executor: ToolExecutor,
        *,
        cancellation_event=None,
    ):
        self.reasoner, self.executor = reasoner, executor
        self.cancellation_event = cancellation_event

    def _stop_if_cancelled(self, state, *, model="", effort="") -> bool:
        if self.cancellation_event is None or not self.cancellation_event.is_set():
            return False
        state.error = "Agent 请求已取消。"
        state.add_step(AgentStep(
            step_id=state.step_count + 1,
            action="STOP",
            model=model,
            effort=effort,
            reasoning_summary="检测到客户端取消请求，停止继续调用模型或工具。",
            success=False,
            error=state.error,
        ))
        state.finished = True
        debug.log("AgentToolLoop", "CANCEL → request cancellation observed")
        return True

    @staticmethod
    def _canonical_arguments(action, tool, arguments):
        """Normalize semantically equivalent tool calls before duplicate detection."""
        import re

        args = arguments if isinstance(arguments, dict) else {}
        if tool == "search" or action == "SEARCH":
            query = re.sub(r"\s+", " ", str(args.get("query", ""))).strip().lower()
            source = str(args.get("source", "")).strip().lower() or "auto"
            categories = args.get("categories", [])
            if not isinstance(categories, list):
                categories = []
            categories = sorted({
                re.sub(r"\s+", " ", str(item)).strip().lower()
                for item in categories if str(item).strip()
            })
            try:
                max_results = max(
                    int(args.get("max_results", ToolExecutor.DEFAULT_SEARCH_RESULTS)),
                    ToolExecutor.DEFAULT_SEARCH_RESULTS,
                )
            except (TypeError, ValueError):
                max_results = args.get("max_results")
            return {
                "query": query,
                "source": source,
                "categories": categories,
                "max_results": max_results,
                "sort_by": str(args.get("sort_by", "")).strip() or "relevance",
                "sort_order": str(args.get("sort_order", "descending")).strip().lower(),
            }

        if tool == "verify" or action == "VERIFY":
            return {"claim": re.sub(r"\s+", " ", str(args.get("claim", ""))).strip().lower()}

        if tool == "calculate" or action == "CALCULATE":
            return {"expression": re.sub(r"\s+", "", str(args.get("expression", "")))}

        if tool == "workspace_write":
            import hashlib
            content = args.get("content")
            digest = (
                hashlib.sha256(content.encode("utf-8")).hexdigest()
                if isinstance(content, str)
                else str(args.get("content_sha256", ""))
            )
            return {
                "path": str(args.get("path", "")),
                "content_sha256": digest,
            }

        if tool == "assess" or action == "ASSESS":
            concepts = args.get("concepts", [])
            if not isinstance(concepts, list):
                concepts = []
            return {
                "concepts": sorted({
                    re.sub(r"\s+", " ", str(item)).strip().lower()
                    for item in concepts if str(item).strip()
                }),
                "primary_concept": re.sub(
                    r"\s+", " ", str(args.get("primary_concept", ""))
                ).strip().lower(),
                "question": re.sub(
                    r"\s+", " ", str(args.get("question", ""))
                ).strip().lower(),
                "difficulty": str(args.get("difficulty", "graduate")).strip().lower(),
                "question_type": str(args.get("question_type", "open_ended")).strip().lower(),
            }

        return args

    @classmethod
    def _fingerprint(cls, action, tool, arguments):
        import json
        return action, tool, json.dumps(
            cls._canonical_arguments(action, tool, arguments),
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        )

    @staticmethod
    def _answer_fingerprint(decision):
        import json
        return (
            "ANSWER",
            json.dumps(
                {
                    "answer": str(decision.answer or "").strip(),
                    "claims": decision.claims or [],
                },
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            ),
        )

    def _repeated_tool(self, state, decision):
        if decision.action not in {"SEARCH", "CALCULATE", "VERIFY", "ASSESS", "TOOL"}:
            return False
        fp = self._fingerprint(decision.action, decision.tool or decision.action.lower(), decision.arguments)
        return any(
            self._fingerprint(s.action, s.tool or s.action.lower(), s.arguments) == fp
            for s in state.steps
        )

    @staticmethod
    def _claim_key(claim):
        import re
        return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", str(claim or "").strip().lower())

    @classmethod
    def _verified_claim_keys(cls, state):
        verified = set()
        for step in state.steps:
            if step.action != "VERIFY" or not step.success or not isinstance(step.observation, dict):
                continue
            if step.observation.get("verification_status") != "MATCHED":
                continue
            key = cls._claim_key(step.observation.get("claim", ""))
            if key:
                verified.add(key)
        return verified

    @classmethod
    def _claims_verified(cls, state):
        claims = [
            cls._claim_key(item.get("claim", "") if isinstance(item, dict) else item)
            for item in state.claims
        ]
        claims = [claim for claim in claims if claim]
        if not claims:
            return True
        verified = cls._verified_claim_keys(state)
        return all(claim in verified for claim in claims)

    def _decide(self, state):
        import inspect
        decide = self.reasoner.decide
        try:
            params = list(inspect.signature(decide).parameters.values())
            if any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params) or len(params) >= 2:
                specs = self.executor.tool_specs() if hasattr(self.executor, "tool_specs") else []
                return decide(state, specs)
        except (TypeError, ValueError):
            pass
        return decide(state)

    def _execute(self, tool, arguments, state):
        import inspect
        execute = self.executor.execute
        try:
            signature = inspect.signature(execute)
            params = signature.parameters
            if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()) or "state" in params:
                return execute(tool, arguments, state=state)
        except (TypeError, ValueError):
            pass
        return execute(tool, arguments)

    def run(self, state):
        evidence_store = EvidenceStore(state.evidence)
        last_blocked_answer = None
        if hasattr(state.student.mind, "begin_interaction"):
            state.student.mind.begin_interaction()
        with debug.scope("AgentToolLoop", "RUN"):
            while not state.finished:
                if self._stop_if_cancelled(state):
                    break
                if state.max_steps is not None and state.step_count >= state.max_steps:
                    state.error = f"达到 Agent 最大安全步数上限：{state.max_steps}。"
                    state.add_step(AgentStep(
                        step_id=state.step_count + 1, action="STOP",
                        reasoning_summary="达到安全步数上限，停止继续调用。",
                        success=False, error=state.error,
                    ))
                    state.finished = True
                    break

                saved_goals = list(state.student.mind.long_term.desires) + list(state.student.mind.short_term.desires)
                state.goal_context = GoalMatcher.context_for(state.question, state.goal, saved_goals)
                debug.log("AgentToolLoop", f"GOAL CONTEXT → matched={len(state.goal_context)}")
                debug.log("AgentToolLoop", f"REASON → step={state.step_count + 1}")
                decision = self._decide(state)
                if self._stop_if_cancelled(
                    state,
                    model=getattr(decision, "model", ""),
                    effort=getattr(decision, "effort", ""),
                ):
                    break
                debug.log("AgentToolLoop", f"DECISION → {decision.action}")

                if decision.action != "ANSWER":
                    last_blocked_answer = None
                elif last_blocked_answer is not None and self._answer_fingerprint(decision) == last_blocked_answer:
                    state.error = "Agent 检测到重复且持续被 Harness 拒绝的 ANSWER，已停止。"
                    state.add_step(AgentStep(
                        step_id=state.step_count + 1,
                        action="STOP",
                        model=decision.model,
                        effort=decision.effort,
                        reasoning_summary="同一 ANSWER 在 Harness 拒绝后再次重复，停止以避免无限循环。",
                        success=False,
                        error=state.error,
                    ))
                    state.finished = True
                    debug.log(
                        "AgentToolLoop",
                        "ANSWER LOOP GUARD → repeated blocked ANSWER",
                    )
                    break

                if decision.goal:
                    state.goal = decision.goal
                if decision.task_type:
                    state.task_type = decision.task_type
                if decision.domain:
                    state.domain = decision.domain
                if decision.action == "ANSWER":
                    state.claims = decision.claims or []
                if decision.evidence_relevance:
                    state.evidence_relevance = decision.evidence_relevance
                assessment_requested = getattr(state, "assessment_requested", None)
                if assessment_requested is None:
                    assessment_requested = getattr(
                        getattr(state, "task_analysis", None),
                        "assessment_requested",
                        None,
                    )
                if decision.action == "ASSESS" and assessment_requested is False:
                    state.error = "ASSESSMENT_NOT_REQUESTED: 只有用户明确要求测试时才能生成题目。"
                    state.add_step(AgentStep(
                        step_id=state.step_count + 1,
                        action="ASSESS_BLOCKED",
                        model=decision.model,
                        effort=decision.effort,
                        reasoning_summary="用户未明确要求测试，拒绝自动生成测评题。",
                        success=False,
                        error=state.error,
                    ))
                    debug.log(
                        "AgentToolLoop",
                        "ASSESS BLOCKED → explicit assessment request required",
                    )
                    state.finished = True
                    break

                if decision.knowledge_relations and state.knowledge_graph is not None:
                    for relation in decision.knowledge_relations:
                        source = relation["source"]
                        target = relation["target"]
                        evidence_refs = relation.get("evidence_refs", [])
                        valid_refs = [
                            ref for ref in evidence_refs
                            if isinstance(ref, int)
                            and 0 <= ref < len(state.evidence)
                            and isinstance(state.evidence[ref], dict)
                            and str(state.evidence[ref].get("harness_relevance", "UNCERTAIN")).upper()
                            in {"DIRECT", "PARTIAL"}
                        ]
                        source_id = state.knowledge_graph._id(source)
                        target_id = state.knowledge_graph._id(target)
                        edge_key = (source_id, target_id, relation["relation"])
                        existing_relation = edge_key in state.knowledge_graph.edges
                        if not existing_relation and not valid_refs:
                            debug.log(
                                "AgentToolLoop",
                                f"KNOWLEDGE RELATION SKIP → new relation lacks DIRECT/PARTIAL evidence: "
                                f"{source!r} -[{relation['relation']}]-> {target!r}",
                            )
                            continue
                        evidence_payload = [
                            {
                                "index": ref,
                                "source": state.evidence[ref].get("source"),
                                "title": state.evidence[ref].get("title"),
                                "identifier": state.evidence[ref].get("identifier"),
                                "harness_relevance": state.evidence[ref].get("harness_relevance", "UNCERTAIN"),
                            }
                            for ref in valid_refs
                        ]
                        state.knowledge_graph.add_relation(
                            source,
                            target,
                            relation["relation"],
                            relation["confidence"],
                            evidence=evidence_payload,
                        )
                        debug.log(
                            "AgentToolLoop",
                            f"KNOWLEDGE RELATION → {source} -[{relation['relation']}]-> {target} confidence={relation['confidence']:.2f}, evidence_refs={valid_refs}",
                        )
                if decision.student_model_update:
                    state.student.apply_mind_update(decision.student_model_update)
                if decision.belief_revisions:
                    state.student.mind.revise_beliefs(decision.belief_revisions, state.evidence)

                step_id = state.step_count + 1
                if decision.action in {"ANSWER", "STOP"}:
                    if decision.action == "ANSWER":
                        if not str(decision.answer or "").strip():
                            state.error = "ANSWER 缺少非空 answer，Harness 拒绝完成空回答。"
                            debug.log(
                                "AgentToolLoop",
                                "ANSWER BLOCKED → EMPTY_ANSWER",
                            )
                            state.add_step(AgentStep(
                                step_id=step_id,
                                action="ANSWER_BLOCKED",
                                model=decision.model,
                                effort=decision.effort,
                                reasoning_summary="模型声明 ANSWER，但没有提供可交付答案。",
                                success=False,
                                error="EMPTY_ANSWER: ANSWER 必须提供非空 answer。",
                            ))
                            state.finished = True
                            break
                        verified = self._claims_verified(state)
                        # Evidence and claims are guidance for auditability, not a
                        # hard lock on ordinary study answers. VERIFY is optional:
                        # a lexical matcher can reject a valid claim merely because
                        # the evidence is in another language or uses different
                        # terminology. The Reasoner may still answer with the
                        # available evidence and should state uncertainty when needed.
                        answer_text = str(decision.answer or "").strip()
                        if state.evidence and state.claims and not verified:
                            # Never block an answer. Instead, make unsupported
                            # external claims visible to the learner.
                            uncertain = []
                            verified_keys = self._verified_claim_keys(state)
                            for item in state.claims:
                                claim = str(item.get("claim", "") if isinstance(item, dict) else item).strip()
                                if claim and self._claim_key(claim) not in verified_keys:
                                    uncertain.append(claim)
                            if uncertain:
                                answer_text += (
                                    "\n\n【证据说明】以下内容未获得当前检索证据的直接 MATCHED 支持，"
                                    "请将其视为基于模型知识的解释，而非已被本轮证据直接证实：\n"
                                    + "\n".join(f"- {claim}" for claim in uncertain)
                                )
                            debug.log(
                                "AgentToolLoop",
                                f"ANSWER EVIDENCE NOTE → {len(uncertain)} claim(s) lack direct MATCHED evidence; allowing answer",
                            )
                        elif state.evidence and not state.claims:
                            answer_text += (
                                "\n\n【证据说明】本回答使用了检索结果，但当前没有提交可逐条核查的 claims；"
                                "因此不能把回答中的具体事实视为已被本轮证据直接证实。"
                            )
                            debug.log(
                                "AgentToolLoop",
                                "ANSWER EVIDENCE NOTE → no explicit claims; allowing answer with uncertainty notice",
                            )
                        state.final_answer = answer_text
                    else:
                        state.error = decision.finish_reason or decision.reasoning_summary
                    state.add_step(AgentStep(
                        step_id=step_id, action=decision.action, model=decision.model,
                        effort=decision.effort,
                        reasoning_summary=decision.reasoning_summary,
                        success=decision.action == "ANSWER", error=state.error or "",
                    ))
                    state.finished = True
                    break
                tool = decision.tool or decision.action.lower()
                if self._repeated_tool(state, decision):
                    state.error = "Agent 检测到重复工具调用，已停止。"
                    state.add_step(AgentStep(
                        step_id=step_id, action="STOP", model=decision.model, effort=decision.effort, tool=tool,
                        arguments=decision.arguments or {},
                        reasoning_summary="检测到等价的重复工具调用，停止以避免无意义循环。",
                        success=False, error=state.error,
                    ))
                    state.finished = True
                    break

                try:
                    observation = self._execute(tool, decision.arguments or {}, state)
                    search_results = observation.get("results", []) if isinstance(observation, dict) else observation
                    success = not (decision.action == "SEARCH" and not search_results)
                    error = "" if success else "SEARCH_EMPTY: 搜索请求成功，但没有返回结果。"
                    error_type = "" if success else "SEARCH_EMPTY"
                except Exception as exc:
                    error_type = type(exc).__name__
                    error = f"{error_type}: {exc}"
                    observation = {"status": "ERROR", "error_type": error_type, "error": str(exc)}
                    success = False
                    debug.log(
                        "AgentToolLoop",
                        f"ACT FAILED → action={decision.action}, tool={tool}, error={error_type}: {exc}",
                    )

                state.add_step(AgentStep(
                    step_id=step_id, action=decision.action, model=decision.model,
                    tool=tool, arguments=ToolExecutor.audit_arguments(tool, decision.arguments),
                    reasoning_summary=decision.reasoning_summary,
                    observation=observation, success=success, error=error,
                ))

                if decision.action == "SEARCH" and success and observation:
                    search_results = observation.get("results", []) if isinstance(observation, dict) else observation
                    evidence_store.add_many(search_results)
                    state.evidence = evidence_store.items
                    if state.knowledge_graph is not None:
                        state.knowledge_graph.learn_from_search(
                            str((decision.arguments or {}).get("query", "")),
                            search_results,
                        )
                elif decision.action == "SEARCH" and not success:
                    strategy = SearchStrategy.guidance(
                        state.steps,
                        error_type=error_type,
                    )
                    if isinstance(observation, SearchObservation):
                        observation.search_strategy = strategy
                    elif isinstance(observation, dict):
                        observation["search_strategy"] = strategy
                    debug.log(
                        "AgentToolLoop",
                        f"SEARCH RECOVERY → required_change={strategy.get('required_change')}",
                    )

                if decision.action == "VERIFY" and success and isinstance(observation, dict):
                    debug.log(
                        "AgentToolLoop",
                        f"VERIFY RESULT → claim={observation.get('claim', '')!r}, status={observation.get('verification_status', 'UNCERTAIN')}",
                    )
                debug.log(
                    "AgentToolLoop",
                    f"OBSERVE → action={decision.action}, success={success}, error_type={error_type or 'none'}",
                )
                state.last_observation = observation
                state.last_error_type = error_type if not success else ""
                if not success:
                    state.recovery_count += 1
                if decision.action == "ASSESS" and success:
                    state.finished = True
                    debug.log("AgentToolLoop", "ASSESSMENT → waiting for student answer")
                    break
                debug.log("AgentToolLoop", "OBSERVE → fed back to LLM")

            return state
