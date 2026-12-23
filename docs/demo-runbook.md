# Study Agent demo runbook

This is a UI-first recording guide for the current portfolio revision. The recording is content-driven: use the time needed to make the implementation and evidence understandable. Do not pad the recording or omit necessary qualifications to meet a duration target.

## Demo objective

Present one honest story:

**learner interaction → adaptive teaching behavior → inspectable runtime architecture → controlled evaluation → limitations**

The browser UI is the product-facing entry point. The UI interaction demonstrates that the agent can respond to a learner's stated understanding and change its next instructional move within the conversation. The controlled runtime evaluation and repository artifacts support the separate claim that explicit, seeded learner-state evidence can affect runtime task context and teaching strategy.

Do not conflate these two forms of evidence. A conversational response that changes after a learner says "I know this" is not, by itself, proof that the persistent SQLite learner model was read or updated. In the observed UI session, the status line displayed `steps=1, evidence=0, claims=0`; do not describe that particular turn as a successful persistent-evidence demonstration.

## Before recording

1. Start the API from the repository root and open `http://127.0.0.1:8001/`.
2. Confirm that the UI shows the API as online and that the intended model is selected. The current observed setup used `gpt-5-mini`; do not expose provider credentials or configuration files.
3. Start a clean conversation. Close unrelated tabs/windows and hide personal notifications.
4. Keep these repository pages ready in separate tabs:
   - `README.md`;
   - `examples/learner_adaptation_cases.example.jsonl`;
   - `docs/learner-adaptation-blind-review-results.md`;
   - `docs/internship-portfolio-brief.md`.

## Recording sequence

### Part 1 — Introduce the project in the running UI

Show the browser UI, model selector, conversation panel, and API connection indicator.

Explain:

> Study Agent is an independent AI learning-agent prototype. It combines a tool-using agent workflow with an explicit learner model and adaptive teaching components. The aim is to make the path from learner evidence to teaching decisions inspectable, rather than treating a fluent answer as proof of personalization.

Identify it as a research prototype, not a validated educational product.

### Part 2 — Demonstrate an actual learner interaction

Use the Softmax conversation already tested, or repeat it in a clean conversation if the session is available and stable.

1. Ask for help understanding why subtracting the maximum logit improves Softmax numerical stability. Ask the agent to diagnose understanding through questions rather than immediately giving a complete explanation.
2. When it asks diagnostic questions, respond truthfully. If you already know the basics, say so; do not pretend to have a misconception.
3. Ask it to raise the difficulty and test the underlying reasoning.
4. Show the subsequent response and explain the observed change: in the recorded interaction, the agent moved from four introductory diagnostic questions to two more advanced prompts about the Softmax shift-invariance proof and overflow/underflow.

Narration boundary:

> This is evidence of in-conversation instructional adaptation to the learner's stated response. It does not, on its own, establish that persistent learner-state evidence was retrieved or updated.

Do not claim that the system diagnosed mastery correctly from a validated assessment. Do not stage incorrect answers or fabricate system output. If the live response differs from the observed interaction, describe only what actually appears on screen.

### Part 3 — Explain the architecture and explicit learner evidence

Open the README architecture overview, then open `examples/learner_adaptation_cases.example.jsonl`.

Use the `softmax-weak` synthetic fixture. Explain that it contains explicit assessment evidence, including:
- linear algebra: correct, high-confidence, repeated evidence;
- softmax: incorrect, lower-confidence, repeated evidence.

Clarify that the records are synthetic fixtures, not real-student data. The fixture provides controlled input to the evaluation; it does not prove that the system can infer mastery accurately from arbitrary conversation.

Briefly identify the implemented path:
- TaskAnalyzer and the Reason → Act → Observe agent loop;
- structured evidence tracking;
- SQLite-backed learner model;
- Teacher strategy selection;
- TeachingValidator review.

Only describe components as having executed in the demonstrated interaction if the visible trace or corresponding saved runtime record supports that statement.

### Part 4 — Present the actual evaluation

Open `docs/learner-adaptation-blind-review-results.md` and show the design and results.

The runtime-level paired comparison comprised:
- two synthetic learning cases;
- Stateless and Learner-aware conditions;
- three repeats per case and condition;
- 12 generated responses total;
- `gpt-5-mini` pinned across the relevant runtime model roles.

Three AI evaluators independently rated blinded answers on clarity, structure, understanding support, and cognitive-load management.

Report the result exactly:
- Learner-aware: **4.17/5**;
- Stateless: **4.28/5**;
- descriptive difference: **−0.11**.

Interpretation:
- execution records showed that explicit learner evidence changed task context and selected teaching strategy in the tested cases;
- the initial blinded AI review did not show a corresponding perceived-quality advantage;
- cognitive-load management was the weakest shared dimension (mean 3.61/5).

These are exploratory AI ratings, not human-student ratings, expert-panel judgments, correctness scores, or learning-outcome measures. Do not call the difference statistically significant or claim that Stateless is generally better.

### Part 5 — Engineering credibility and close

Show selected implementation and engineering evidence in the repository:
- the agent architecture and key modules;
- SQLite learner-state persistence;
- automated tests and the CI workflow link recorded in the portfolio brief;
- metadata-only token usage logging disclosure.

Keep this section selective. Do not expose API keys, `config/providers.json`, private logs, personal data, or unrelated browser tabs.

Close with:

> The current evidence supports a narrow claim: Study Agent can use explicit, seeded learner-state evidence to change runtime task context and teaching strategy in the tested synthetic cases. The first blinded AI review did not show a corresponding answer-quality gain. The live UI also demonstrates in-conversation adjustment to learner feedback, but that should not be confused with proof of persistent learner-model adaptation. The next research question is when this additional structure is useful, and whether its benefit varies across models with different capabilities; that comparison has not yet been tested.

## Recording checklist

- [ ] Use the real running UI; do not use mockups or fabricated outputs.
- [ ] Use synthetic learner fixtures only when showing explicit learner evidence.
- [ ] Distinguish conversational adaptation from persistent learner-model evidence.
- [ ] Keep the 12-output experiment separate from any live UI interaction.
- [ ] Keep the negative/inconclusive quality result visible.
- [ ] State that no real-student learning, retention, or transfer outcomes have been measured.
- [ ] Keep API keys, provider configuration, private logs, and personal information off-screen.
- [ ] Ensure every spoken claim matches the visible UI, repository, runtime records, and evaluation report.

## Claim boundaries

Supported:
- the UI can run a real Study Agent conversation through the local API;
- the observed conversation changed the next instructional prompt after the learner stated prior knowledge;
- the controlled runtime evaluation showed that seeded learner evidence changed task context and teaching strategy in the tested cases;
- the 12-output exploratory review did not show a learner-aware answer-quality advantage.

Not established:
- persistent learner-model updates from the observed UI exchange;
- accurate diagnosis of real learner mastery;
- superior educational quality or improved learning outcomes;
- generalization beyond the two synthetic benchmark cases;
- that smaller models benefit more than larger models. This is a future research hypothesis, not a current result.
