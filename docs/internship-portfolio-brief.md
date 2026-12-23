# Internship portfolio brief — Study Agent

**Project type:** Independent personal software project  
**Positioning:** Learner-aware AI learning-agent research prototype  
**Evidence status:** Engineering implementation and exploratory evaluation; not a validated educational intervention

## 30-second project summary

Study Agent is an AI learning-agent prototype that combines a dynamic tool-using agent loop, evidence tracking, an explicit assessment-based learner model, and adaptive teaching. Its central design question is how an agent can use evidence about a learner's current knowledge to change its teaching decisions without treating uncertain learner-state estimates as established facts.

The implementation separates task analysis, agent action selection, tool execution, learner-state storage, teaching strategy selection, and a second-pass teaching validator. The learner model is persisted in SQLite. The project is designed to make intermediate decisions inspectable and testable rather than evaluating the system only by whether its final answer sounds fluent.

## What I implemented

- **Agent workflow:** TaskAnalyzer and a dynamic Reason → Act → Observe loop with SEARCH, CALCULATE, VERIFY, ASSESS, ANSWER, and STOP actions.
- **Evidence handling:** structured evidence records, relevance/coverage metadata, claim tracking, and verification observations.
- **Learner model:** SQLite-backed concept graph and assessment history, with explicit learner stages and evidence-driven updates.
- **Adaptive teaching:** learner-state context is made available to TaskAnalyzer and Teacher; the Teacher selects a rule-based instructional strategy from known, weak, learning, and misconception signals.
- **Teaching review:** a separate model-based TeachingValidator can flag major errors, request a revision, or return uncertainty.
- **Engineering quality:** automated tests across Python 3.11 and 3.13, plus a separate Coder sandbox security workflow.
- **Observability:** metadata-only token usage logging for supported OpenAI-compatible API responses; prompts, completions, and API keys are not written to the usage log.

## Evaluation evidence

### Runtime-level paired comparison

I ran an exploratory, model-pinned comparison through the actual Study Agent runtime:

- 2 synthetic learning cases;
- Stateless vs. Learner-aware conditions;
- 3 repeats per case and condition;
- 12 generated responses total;
- `gpt-5-mini` pinned across TaskAnalyzer, Agent actions, Teacher, and TeachingValidator.

The raw records include learner state before the run, task-analysis summary, selected teaching strategy, final answer, action trace, timing, and validation metadata.

Three AI evaluators independently rated the blinded answers on clarity, structure, understanding support, and cognitive-load management. The overall descriptive mean was **4.17/5 for Learner-aware** and **4.28/5 for Stateless** (difference: **−0.11**). The result does not demonstrate a perceived-quality advantage for learner-aware teaching. However, the execution records show that explicit learner evidence changed the task context and selected teaching strategy in the tested cases.

The most consistent weakness was cognitive-load management (mean 3.61/5 across evaluators). This became a concrete improvement target rather than being hidden behind an overall score.

### What this evidence does and does not establish

It supports the limited engineering claim that the runtime can consume seeded learner-state evidence and change its teaching strategy in these synthetic cases.

It does **not** establish:
- improved learning, retention, transfer, or engagement for real students;
- generalization beyond the two tested synthetic cases;
- that the current learner-state estimates are psychometrically valid;
- that AI evaluator scores are equivalent to human learner or expert judgments.

The evaluators were GPT-6, DeepSeek's web product (underlying model identity not independently exposed in the record), and Claude Sonnet 5.5 Medium. Their ratings are AI-assisted exploratory assessments and may contain correlated biases.

### Next research question (not yet tested)

A plausible follow-up is whether structured learner modeling provides greater benefit to smaller-capability models than to stronger models that already perform learner adaptation well in-context. This is a hypothesis only. The current 12-output evaluation pins one model (`gpt-5-mini`) and cannot establish a model-size interaction or a small-model advantage. A future controlled cross-model study would need matched tasks, learner evidence, runtime conditions, and evaluation criteria, while accounting for latency and cost.

## Reproducibility and current repository status

- Main project repository: [Erdoschn/Study-agent](https://github.com/Erdoschn/Study-agent)
- Portfolio / evaluation pull request: [PR #52](https://github.com/Erdoschn/Study-agent/pull/52)
- Runtime evaluation report: [Learner adaptation blind review results](learner-adaptation-blind-review-results.md)
- Evaluation runner: `scripts/evaluate_learner_adaptation.py`
- Evaluation protocol: [Learner adaptation evaluation](learner-adaptation-evaluation.md)
- CI for code revision `cc463e0`: [Workflow #1347](https://github.com/Erdoschn/Study-agent/actions/runs/51239925379) — security checks and pytest on Python 3.11 and 3.13 all passed. This run does not cover subsequent portfolio-documentation commits.

The separate 48-request learner-conditioned pilot is still a design-stage, standalone profile-conditioned generation experiment. It has not been generated and is not evidence about the Study Agent runtime. It is optional follow-up work, not a prerequisite for presenting the current project honestly.

## CV-ready project entry

**Study Agent — Learner-aware AI Learning Agent | Independent Project**

- Built an AI learning-agent prototype integrating a tool-using reasoning loop, structured evidence tracking, a SQLite-backed learner model, adaptive teaching strategy selection, and model-based answer validation.
- Implemented a model-pinned runtime evaluation comparing Stateless and Learner-aware conditions across 12 generated responses; preserved execution traces and conducted blinded AI-assisted review with three evaluators.
- Found that learner-state evidence changed teaching strategy, while the initial review did not show a quality gain (4.17 vs. 4.28/5); identified cognitive load and validator-metric consistency as follow-up engineering/evaluation targets.
- Added automated regression coverage and CI across Python 3.11/3.13; documented synthetic-data, AI-evaluation, and real-learning-outcome limitations.

## Demo plan — content-driven, no fixed duration

The detailed [UI-first demo runbook](demo-runbook.md) contains the recording sequence, evidence to inspect, and claim boundaries.

The demo should be as long as needed to make the implementation and evidence understandable. Do not add filler to reach a target duration, and do not cut a necessary explanation merely to stay under an arbitrary limit. Prioritize a coherent, reproducible walkthrough over showing every feature.

### 1. Establish the problem and the project claim

**Show:** the running browser UI first, followed by the central architecture.

**Explain:** a generic chatbot can produce an explanation, but that alone does not demonstrate learner-aware teaching. Study Agent attempts to make learner evidence an explicit input to task analysis and teaching decisions, while keeping those decisions inspectable.

**Make clear:** this is an independent research prototype, not a deployed or educationally validated product.

### 2. Walk through the actual runtime

**Show:** one representative learning task in the browser UI. Distinguish the visible conversational adaptation from the seeded learner-state runtime evidence shown in the evaluation artifacts.

**Explain:** what each component contributes and how the agent decides whether it needs to search, calculate, verify, assess, answer, or stop. Use actual runtime traces or logs to support the explanation; do not imply that a component ran if it was not part of the demonstrated execution.

**Evidence to capture:** the input, selected actions, relevant tool outputs, final teaching response, and validation result.

### 3. Demonstrate the learner model and adaptation

**Show:** a seeded synthetic assessment record and the corresponding learner-state representation from the repository artifacts. Do not imply that the current UI visibly exposes persistent learner-state records unless that is separately verified.

**Explain:** which learner evidence is available, how it affects task analysis or teaching strategy, and what changed between conditions. Distinguish observed assessment evidence from inferred or uncertain learner state.

**Do not claim:** that the learner-aware answer is better, that the system has accurately diagnosed a real student's ability, or that a conversational statement alone proves mastery.

### 4. Connect the demo to the evaluation

**Show:** the evaluation report and, if useful, a small number of raw records demonstrating the paired conditions and preserved execution traces.

**Explain the protocol:** two synthetic cases, two conditions, three repeats per case and condition, twelve runtime-generated responses, with `gpt-5-mini` pinned for the relevant runtime model roles. Three AI evaluators reviewed blinded answers across four dimensions.

**Report the result accurately:** Learner-aware 4.17/5 versus Stateless 4.28/5, a difference of −0.11. This exploratory review did not show a quality advantage. The runtime records did show changes in task context and teaching strategy. Cognitive-load management was the clearest weakness (mean 3.61/5).

**Explain the interpretation:** the result is not a learning-outcome study and the AI ratings are not equivalent to independent human expert or student judgments. The value of this first evaluation is that it tests a concrete runtime claim and exposes a specific weakness, not that it proves personalization works.

### 5. Show engineering discipline and close with limitations

**Show selectively:** the SQLite-backed learner-state persistence, relevant automated tests or CI results, and the metadata-only token usage logging design. Avoid spending time on implementation details that do not help explain the project.

**Explain:** how the system makes intermediate state inspectable, how regressions are checked, and what information the usage logger does and does not retain.

**State the boundaries:** the evaluation uses synthetic cases; there are no real-student learning, retention, or transfer results; AI evaluators may share biases; and the current evidence is too small to support broad generalization.

**Close with the next research/engineering step:** improve cognitive-load management and audit TeachingValidator metric consistency before making stronger educational claims.

### Recording checklist

- Use a clean, working project state and remove unrelated windows or notifications.
- Prefer one end-to-end task over a collection of disconnected feature clips.
- Keep the screen readable; zoom in on traces, learner-state records, and evaluation tables when needed.
- Use synthetic learner data only. Do not expose API keys, private user data, or local secrets.
- If a live run is unreliable, use genuine captured runtime records and label them as recorded evidence; do not present a mockup as a live run.
- Make sure the spoken claims match what is visibly demonstrated and what the evaluation report actually supports.

## Suggested interview explanation

"I did not want to claim personalization just because an LLM prompt contains a student profile. I built an explicit learner-state path into the runtime and checked whether that state actually changes task analysis and teaching strategy. The first small evaluation shows that it does change the strategy, but the blinded AI review did not show a corresponding quality improvement. I treat that as useful evidence: it exposed cognitive-load issues and motivated more targeted evaluation, rather than allowing me to claim success from implementation alone."
