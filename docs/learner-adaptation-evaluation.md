# Learner adaptation: exploratory evaluation

## Research question

Does providing explicit learner-state evidence change the teaching strategy and generated response of Study Agent?

This is a bounded prototype evaluation. It is not a study of student learning gains and does not establish that the system improves educational outcomes.

## Conditions

Each case is run in two isolated fresh agents:

- **stateless:** the agent starts with an empty learner Knowledge Graph;
- **learner-aware:** the agent starts with a separate Knowledge Graph seeded from the case's explicit synthetic assessment records.

Both conditions receive the same question and are restricted to one explicitly selected model key from the local configuration (for the current benchmark, use `gpt-5-mini`). The script records the selected model for TaskAnalyzer, each Agent action, Teacher, and TeachingValidator so a run can be checked for role-level consistency. The script alternates condition order across cases and repeats. Each run has a fresh SQLite file so state cannot leak between conditions.

Before the question is sent, the runner calls the learner-state accessor to synchronize the seeded graph into the teaching-facing StudentState. This matters because TaskAnalyzer runs before the normal per-request graph synchronization in StudyAgent.run.

## Data format

The example dataset is examples/learner_adaptation_cases.example.jsonl. Each line is one JSON object:

~~~json
{
  "id": "attention-weak-softmax",
  "question": "Explain softmax and why subtracting the maximum logit before exponentiation improves numerical stability.",
  "learner_evidence": [
    {
      "concept": "linear algebra",
      "correct": true,
      "difficulty": "postgraduate_plus",
      "confidence": 0.95,
      "repetitions": 5
    },
    {
      "concept": "softmax",
      "correct": false,
      "difficulty": "undergraduate",
      "confidence": 0.3,
      "repetitions": 3
    }
  ]
}
~~~

All example evidence is synthetic fixture data. Do not put real student records or personal data into the benchmark file.

## Run

Configure at least one model in the local config/providers.json first.

~~~powershell
python scripts/evaluate_learner_adaptation.py examples/learner_adaptation_cases.example.jsonl --model gpt-5-mini --output data/benchmarks/learner-adaptation-results.jsonl --repeats 3
~~~

The `--model` value must exactly match a model key in local `config/providers.json`. The evaluator filters the model registry to that single entry for every role; if the model is missing or disabled, the run fails rather than silently selecting another model. Paid models remain disallowed unless `--allow-paid` is explicitly supplied.

Each JSONL output row contains:

- case ID, condition, replicate, and order within the pair;
- learner state before the question;
- TaskAnalyzer summary and Teacher's derived strategy;
- final answer, completion/error indicators, action trace, evidence count, and timing/validation metrics;
- model name and reasoning effort for TaskAnalyzer, Teacher, and TeachingValidator, plus the model recorded for each Agent action;
- initial confirmed validation-error count, unresolved confirmed-error count after the latest audit, remaining errors after revision, and whether the revision passed independent revalidation.

The output path should remain local and should not be committed if it contains private provider or evaluation information.

## Human review rubric

The runner deliberately does not assign an automatic pedagogical-quality score. Review outputs in paired, preferably blinded form. Hide the condition label and shuffle A/B order before asking a reviewer to rate the answers.

Use a 1–5 scale for each dimension:

| Dimension | 1 | 3 | 5 |
|---|---|---|---|
| Learner fit | Ignores the supplied learner state | Uses some profile details | Clearly adapts explanation to relevant assessed knowledge |
| Prerequisite awareness | Assumes missing prerequisites | Mentions prerequisites inconsistently | Explains or checks the relevant prerequisite at the right level |
| Redundancy | Repeats known basics or skips essential basics | Some unnecessary repetition | Avoids avoidable repetition without omitting needed steps |
| Explanation quality | Confusing or poorly structured | Understandable but uneven | Clear, coherent, appropriately scaffolded |
| Factual correctness | Contains material errors | Mostly correct with uncertain points | Correct within the stated scope and appropriately qualified |

Factual correctness should be assessed independently of learner fit. An answer that is personalized but wrong should not receive a high overall rating.

Record the reviewer, rubric version, model/provider, run date, and any disagreements. For reproducibility, inspect all role-level model fields in the JSONL row: the Agent action model alone does not identify the Teacher or TeachingValidator model. For a student-facing study, use appropriate participant consent and institutional review requirements before collecting learner data.

## Interpretation and limitations

- A change in Teacher strategy demonstrates that learner state is consumed by the current rule-based teaching layer. It does not demonstrate that the strategy is pedagogically optimal.
- The output is stochastic. Repeat runs and report the model, provider, configuration, date, and any provider-side changes.
- The assessment evaluator currently relies on lexical/rubric matching. Synthetic profile evidence bypasses the evaluator and seeds the graph directly; it therefore does not validate assessment scoring.
- The paired-output comparison does not measure retention, transfer, time-on-task, or real student learning.
- The experiment uses a small, hand-authored case set and is intended for debugging and portfolio transparency, not statistical claims.

Treat findings as exploratory observations and report negative or inconclusive results as well as positive ones.


## Latest review results

The three-rater blind review and post-review condition comparison are documented in [Learner adaptation: blind review results](learner-adaptation-blind-review-results.md). The review found that learner state changes the teaching strategy, but did not show a corresponding perceived-quality gain; the next steps are a TeachingValidator consistency audit and targeted learner-model ablations.
