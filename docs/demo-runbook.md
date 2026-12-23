# Study Agent demo runbook

This is a UI-first recording guide for the current portfolio revision. The recording is content-driven: use the time needed to make the implementation and evidence understandable. Do not pad the recording or omit necessary qualifications to meet a duration target.

## Demo objective

Present one honest story:

**learner interaction → inspectable Agent runtime → explicit learner evidence → engineering controls → evaluation-design reflection**

The browser UI is the product-facing entry point. A live interaction can demonstrate how the agent responds to what a learner says during the conversation. It does not, by itself, prove that persistent SQLite learner-state evidence was read or updated.

## Before recording

1. Start the local API and open the browser UI at the configured local address.
2. Confirm that the UI shows the API as online and that the intended model is selected. Do not expose provider credentials or configuration files.
3. Start a clean conversation. Close unrelated tabs/windows and hide personal notifications.
4. Keep these repository pages ready:
   - `README.md`;
   - `config/prompts.json`;
   - `core/tool_loop.py`;
   - `core/knowledge_graph.py`;
   - `docs/learner-conditioned-benchmark-specification.md`;
   - `docs/learner-adaptation-blind-review-results.md`.

## Recording sequence

### Part 1 — Introduce the project in the running UI

Show the browser UI, model selector, conversation panel, and API connection indicator.

Explain:

> Study Agent is an independent AI learning-agent prototype. It combines a tool-using agent workflow with an explicit learner model and adaptive teaching components. The aim is to make the path from learner evidence to teaching decisions inspectable, rather than treating a fluent answer as proof of personalization.

Identify it as a research prototype, not a validated educational product.

### Part 2 — Demonstrate an actual learner interaction

Use a real learning task that has already been tested, or repeat it in a clean conversation if the service is stable.

1. Ask the agent to help with a specific concept.
2. Respond truthfully to its diagnostic questions.
3. If appropriate, ask it to adjust the depth or difficulty.
4. Show the subsequent response and describe only the change visible in this run.

Narration boundary:

> This demonstrates in-conversation adaptation to learner feedback. It does not, on its own, establish that persistent learner-state evidence was retrieved or updated.

Do not claim that the system diagnosed mastery correctly from a validated assessment. Do not stage incorrect answers or fabricate system output. If the live response differs from a previous run, describe only what actually appears on screen.

### Part 3 — Explain the Agent runtime and Harness Engineering

Open the relevant source files and explain:

- TaskAnalyzer produces structured task context;
- AgentToolLoop manages the multi-step Reason → Act → Observe cycle;
- AgentReasoner proposes the next action;
- ToolExecutor enforces the allowed tool boundary and executes the action;
- execution state, observations, and limits are maintained by the runtime.

Show the allow-list and at least one concrete safety boundary, such as the restricted AST calculator or the explicit assessment-request check.

Only describe components as having executed in the demonstrated interaction if the visible trace or corresponding saved runtime record supports that statement.

### Part 4 — Show Prompt Engineering and learner-state persistence

Open `config/prompts.json` and show the role-specific prompt organization. Explain how task analysis, reasoning, teaching, and validation have separate responsibilities and structured output expectations.

Then show a synthetic learner assessment fixture and the corresponding KnowledgeGraph representation. Clarify:

- the fixture is synthetic, not real-student data;
- SQLite persists the KnowledgeGraph and assessment-related records;
- not every runtime learner-state structure is persisted in SQLite;
- rule-based learner stages are estimates, not psychometrically validated mastery scores.

### Part 5 — Show engineering quality

Show selected automated tests, the GitHub Actions workflow, and the token-usage logging design.

Do not expose API keys, `config/providers.json`, private logs, personal data, or unrelated browser tabs. Do not claim CI passed for a commit unless you have checked the workflow run for that exact commit.

### Part 6 — Explain the evaluation-design correction

Do not present the old 12-output scores or condition comparison as results.

If discussing the evaluation history, open `docs/learner-adaptation-blind-review-results.md` and show its invalidation notice first.

Explain:

> The first AI review was not a valid test of learner fit because the evaluators were not given the target learner profiles. They could rate general answer presentation, but they could not determine whether an answer was appropriate for the intended learner. I withdrew the scores and conclusions rather than using them as evidence.

Then show the learner-conditioned benchmark specification. Explain that it is a proposed follow-up design in which evaluators see the target learner profile but remain blind to the generation condition. The benchmark is not frozen and no pilot responses have been generated.

## Recording checklist

- [ ] Use the real running UI; do not use mockups or fabricated outputs.
- [ ] Use synthetic learner fixtures only when showing explicit learner evidence.
- [ ] Distinguish conversational adaptation from persistent learner-model evidence.
- [ ] Distinguish SQLite KnowledgeGraph persistence from other runtime learner-state structures.
- [ ] Do not present the invalidated 12-output scores or comparisons as evidence.
- [ ] Label the learner-conditioned benchmark as design-stage, not completed.
- [ ] State that no real-student learning, retention, or transfer outcomes have been measured.
- [ ] Keep API keys, provider configuration, private logs, and personal information off-screen.
- [ ] Ensure every spoken claim matches the visible UI, repository, runtime records, and evaluation report.

## Claim boundaries

Supported:
- the UI can run a real Study Agent conversation through the local API;
- the observed interaction can demonstrate in-conversation adjustment to learner feedback;
- the repository implements a multi-step Agent runtime, Harness-controlled tools, role-specific prompts, and a SQLite-backed KnowledgeGraph;
- the project includes automated tests and CI workflows.

Not established:
- persistent learner-model updates from any particular UI exchange unless the trace proves it;
- accurate diagnosis of real learner mastery;
- superior educational quality or improved learning outcomes;
- generalization beyond the implemented and tested synthetic fixtures;
- any result from the proposed learner-conditioned benchmark.
