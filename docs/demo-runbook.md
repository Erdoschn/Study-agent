# Study Agent demo runbook

This runbook is a practical recording guide for the current portfolio revision. It is content-driven: use the time needed to make the evidence understandable. Do not pad the recording or omit a necessary qualification to meet a duration target.

## Demo objective

Show one coherent chain:

**learner evidence → runtime interpretation → teaching-strategy decision → generated response → evaluation and limitations**

The goal is to demonstrate that the implemented runtime consumes explicit learner-state evidence and that this behavior was tested. The goal is not to claim that personalization has already improved learning outcomes.

## Recommended recording sequence

### Part 1 — Frame the project

Show the repository README and the system overview diagram.

Say, in substance:

> Study Agent is an independent AI learning-agent prototype. I am investigating whether explicit evidence about a learner's current knowledge can change an agent's teaching decisions. I built an inspectable runtime path for that, then evaluated whether the changed strategy also produced a better-rated explanation.

Clarify that this is a research prototype, not a validated educational intervention.

### Part 2 — Show the learner evidence

Open `examples/learner_adaptation_cases.example.jsonl`.

Use the `softmax-weak` fixture. Explain the two synthetic assessment records:

- linear algebra: correct, high confidence, repeated evidence;
- softmax: incorrect, lower confidence, repeated evidence.

Point out that these are synthetic fixtures used for a controlled demonstration, not records from a real student. The fixture gives the system explicit evidence; it does not prove that the learner model can infer mastery accurately from arbitrary conversation.

### Part 3 — Demonstrate the paired runtime

If the local environment is already configured with the exact enabled model key `gpt-5-mini`, run the following from the repository root:

```powershell
python scripts/evaluate_learner_adaptation.py examples/learner_adaptation_cases.example.jsonl --model gpt-5-mini --output data/benchmarks/demo-learner-adaptation.jsonl --repeats 1
```

This makes four runtime calls: two cases × two conditions × one repeat. It is a fresh illustrative run, not a reproduction of the historical 12-output evaluation. It may incur provider charges depending on the local configuration.

The runner creates a separate temporary SQLite learner graph for each condition. The Stateless run starts with an empty graph; the Learner-aware run seeds the synthetic evidence before TaskAnalyzer executes. The output JSONL records learner state, task analysis, teaching strategy, final answer, action trace, timing, and validation metadata.

Inspect the two records for `softmax-weak` and compare:
- `condition`;
- `learner_state_before`;
- `task_analysis`;
- `teaching_strategy`;
- `answer`;
- `actions`.

Show the actual values from the run. Do not pre-script or claim a particular action sequence or wording: model output and tool use can vary. If the model is not configured, the live run fails, or time/cost is a concern, skip the live API call and use genuine saved run records if available. Label saved records as recorded output, not a live execution. Never substitute invented or manually edited records.

**Important distinction:** this one-repeat demonstration is not the 12-output experiment. The 12-output experiment comprised two synthetic cases × two conditions × three repeats, with `gpt-5-mini` pinned across TaskAnalyzer, Agent actions, Teacher, and TeachingValidator.

### Part 4 — Explain the evaluation

Open [Learner adaptation: blind review results](learner-adaptation-blind-review-results.md).

Show the experimental design and the condition comparison:
- Learner-aware: 4.17/5;
- Stateless: 4.28/5;
- difference: −0.11.

Explain that three AI evaluators rated blinded answer text on clarity, structure, understanding support, and cognitive-load management. These are exploratory AI ratings, not human student ratings, expert-panel judgments, correctness scores, or learning-outcome measures.

The defensible interpretation is:
- the runtime records show that learner evidence changed task context and teaching strategy in the tested cases;
- the initial blinded AI review did not show a corresponding perceived-quality advantage;
- cognitive-load management was the weakest shared dimension (mean 3.61/5).

Do not describe the −0.11 difference as statistically significant or as proof that Stateless is generally better.

### Part 5 — Show engineering and close honestly

Use the README architecture diagram to identify the major components. If useful, show the CI workflow link and the metadata-only token usage documentation. Do not expose local provider configuration, credentials, personal usage logs, or unrelated desktop notifications.

Close with the main limitations:
- only two synthetic benchmark cases in the current runtime comparison;
- no real-student participants or learning, retention, or transfer outcomes;
- AI evaluator ratings may contain correlated model biases;
- learner-state assessment and teaching strategy selection are not psychometrically validated;
- TeachingValidator status/metric consistency requires a targeted audit before validator pass rates can be used as quality evidence.

A suitable closing statement:

> The current evidence supports a narrow claim: the runtime can consume explicit learner-state evidence and change its teaching strategy in these test cases. The first quality review did not show that this change made the answers better. My next step is to improve cognitive-load management and audit validator consistency before making stronger claims.

## Recording quality checklist

- [ ] Use synthetic fixture data only.
- [ ] Show one coherent task and its actual runtime evidence.
- [ ] If running the API live, make clear that it is a fresh illustrative run, separate from the historical 12-output experiment.
- [ ] If using saved output, label it as a recorded run.
- [ ] Keep API keys, `config/providers.json`, private logs, and personal data off-screen.
- [ ] Zoom in enough for JSON fields, traces, and result tables to be readable.
- [ ] Ensure every spoken claim matches the code, output, and evaluation report.
- [ ] Keep the negative/inconclusive result visible; do not present implementation as proof of educational effectiveness.

## Artifacts to have open before recording

1. `README.md` — project purpose, implementation map, and architecture.
2. `examples/learner_adaptation_cases.example.jsonl` — synthetic learner evidence.
3. `docs/learner-adaptation-blind-review-results.md` — protocol, score comparison, disagreement, and limitations.
4. `docs/internship-portfolio-brief.md` — project summary and CV-ready framing.
5. This runbook — recording order and claim boundaries.
