# Internship portfolio brief — Study Agent

**Project type:** Independent personal software project  
**Positioning:** Learner-aware AI learning-agent research prototype  
**Evidence status:** Engineering prototype with automated tests; no validated learning-outcome evidence

## 30-second project summary

Study Agent is an AI learning-agent prototype that combines a multi-step tool-using agent runtime, structured evidence handling, an explicit assessment-based learner model, and adaptive teaching components.

Its central design question is:

> How can an AI agent use evidence about a learner's current knowledge to make more appropriate teaching decisions, while keeping the limits of that evidence visible?

The implementation separates task analysis, agent action selection, tool execution, learner-state storage, teaching strategy selection, and a second-pass model-based teaching review. The goal is to make intermediate decisions inspectable and testable rather than judging the system only by whether its final answer sounds fluent.

## What I implemented

- **Agent runtime / Harness Engineering:** TaskAnalyzer and a dynamic Reason → Act → Observe loop, with a ToolExecutor enforcing a tool allow-list, argument contracts, execution limits, cancellation handling, and duplicate-action guards.
- **Prompt Engineering:** role-specific prompts for task analysis, reasoning, teaching, and teaching validation; structured JSON contracts and explicit role boundaries.
- **Evidence handling:** structured evidence records, relevance/coverage metadata, claim tracking, and verification observations.
- **Learner model:** SQLite-backed concept graph and assessment history, with evidence-driven concept-level state updates. Separate runtime learner-state structures are not all SQLite-persisted.
- **Adaptive teaching:** learner-state context is made available to task analysis and Teacher; the current strategy-selection layer is rule-based, not a learned pedagogical policy.
- **Teaching review:** a separate model-based TeachingValidator can flag candidate errors, request revision, or return uncertainty. It is not a formal verifier.
- **Engineering quality:** automated Python tests and GitHub Actions CI. The active runtime is still primarily under `core/`; the modular package migration is incremental.
- **Observability:** metadata-only token usage logging for supported OpenAI-compatible API responses when providers return structured usage data.

## Evaluation status and research integrity

An earlier 12-output comparison of Stateless and Learner-aware runtime conditions was conducted and documented. It has since been **invalidated** because the AI evaluators were not given the target learner profiles. Without the target learner's prior knowledge, strengths, weaknesses, misconceptions, and learning needs, they could not validly judge whether a response fit that learner.

Condition blinding did not fix this construct-validity problem. The previous learner-experience scores, condition comparisons, and derived conclusions are withdrawn. They must not be used as evidence that either condition produced better teaching. The historical report is retained in the repository only for auditability and is prominently marked invalid.

The next proposed design is learner-conditioned evaluation: evaluators receive the target learner profile and learning objective, but do not see which generation condition produced each response. The repository contains a draft specification, synthetic dataset, rubric, and offline request builder. The benchmark is **not frozen and no pilot responses have been generated**. It is not evidence of completed evaluation or improved learning outcomes.

This correction is part of the project's research process: an apparently structured evaluation is not useful if the evaluator lacks the information required to judge the construct being measured.

## Reproducibility and repository

- Main project repository: https://github.com/Erdoschn/Study-agent
- Portfolio / evaluation PR: https://github.com/Erdoschn/Study-agent/pull/52
- Evaluation design: [Learner-conditioned benchmark specification](learner-conditioned-benchmark-specification.md)
- Invalidated historical report: [Archived blind-review report](learner-adaptation-blind-review-results.md)
- Evaluation protocol history: [Learner adaptation evaluation](learner-adaptation-evaluation.md)
- Demo instructions: [Demo runbook](demo-runbook.md)

The learner-conditioned benchmark is currently design-stage. Its dataset, rubric, request construction, and final frozen-commit verification still require review before any model generation or evaluation is run.

## CV-ready project entry

**Study Agent — Learner-aware AI Learning Agent | Independent Project**

- Built a Python-based AI learning-agent prototype with a multi-step Reason–Act–Observe runtime, structured tool execution, evidence tracking, and role-specific LLM orchestration.
- Implemented Harness Engineering controls including tool allow-lists, structured argument contracts, execution limits, cancellation handling, and duplicate-action protection.
- Developed role-specific Prompt Engineering for task analysis, agent reasoning, teaching, and model-based answer validation, using structured outputs and explicit role boundaries.
- Implemented a SQLite-backed concept graph and assessment-driven learner-state updates, with rule-based teaching strategy selection and automated regression tests.
- Audited an initial learner-adaptation evaluation and invalidated its learner-experience conclusions after identifying that evaluators lacked target learner profiles; designed a learner-conditioned follow-up protocol.

## Demo plan — content-driven, no fixed duration

The demo should show the real running browser UI and traceable implementation evidence. Do not add filler to meet a target duration or show every feature. Prioritize a coherent, reproducible walkthrough.

1. **Problem and product:** introduce Study Agent as an independent research prototype, not a validated educational product.
2. **Live interaction:** demonstrate one actual learning conversation and describe only the adaptation visible in that run. Do not equate conversational adaptation with persistent learner-model updates.
3. **Agent runtime:** show TaskAnalyzer, AgentToolLoop, AgentReasoner, ToolExecutor, and the permitted tools. Explain how the Harness controls execution.
4. **Learner model:** show a synthetic assessment fixture and the corresponding SQLite-backed concept state. Label all fixture data as synthetic.
5. **Prompt and validation:** show representative role-specific prompt configuration and the Teacher / TeachingValidator handoff. Do not imply model-based validation is formal proof.
6. **Engineering quality:** show selected tests, CI evidence, and token-usage logging design.
7. **Evaluation reflection:** briefly explain why the first learner-experience review was invalidated: evaluators were not shown target learner profiles. Present the learner-conditioned benchmark only as a proposed follow-up, not a completed experiment.

## Claim boundaries

Supported by the implementation:
- the project contains a multi-step Agent runtime and Harness-controlled tool execution;
- role-specific prompts and structured output contracts are implemented;
- a SQLite-backed KnowledgeGraph records concept-level assessment evidence;
- learner-state context is used by task analysis and teaching components;
- automated tests and CI are part of the engineering workflow.

Not established:
- accurate diagnosis of real students' mastery;
- improved learning, retention, transfer, or engagement;
- superiority over a general-purpose LLM or another tutor;
- validity or reliability of the proposed learner-conditioned benchmark;
- any quantitative teaching-quality advantage from the invalidated 12-output review.

## Suggested interview explanation

"I built Study Agent to explore how learner evidence could influence an AI agent's teaching decisions, rather than simply adding a student profile to a prompt. The project includes a controlled agent runtime, role-specific prompts, a persistent concept-level learner graph, and rule-based teaching adaptation. I also reviewed the first evaluation critically and withdrew its learner-experience conclusions because the evaluators had not been given the target learner profiles. I'm now treating learner-conditioned evaluation as a new design that must be reviewed and frozen before generating results."
