> [!CAUTION]
> **HISTORICAL PROTOCOL — SUPERSEDED FOR LEARNER-EXPERIENCE EVALUATION**
>
> The earlier 12-output Stateless vs. Learner-aware review used evaluators who were not shown the target learner profiles. It therefore could not validly measure learner fit. Its scores and condition comparisons are withdrawn; see [the invalidated historical report](learner-adaptation-blind-review-results.md). Do not reuse the earlier rubric or treat its results as evidence.
>
> The current proposed direction is the [learner-conditioned benchmark specification](learner-conditioned-benchmark-specification.md): evaluators see the target learner profile and learning objective, while generation-condition labels remain hidden. This is a design-stage protocol and has not yet produced evaluation results.

# Learner adaptation: evaluation protocol and design history

## Research question

Does providing explicit learner-state evidence change the teaching strategy and generated response of Study Agent, and does the resulting response better fit the target learner?

This is a bounded evaluation for an independent personal software project. It is not a study of student learning gains and does not establish that the system improves educational outcomes.

## Current evaluation design

The first 12-output experiment compared two conditions (Stateless and Learner-aware) on two synthetic cases. Its results are exploratory and are documented in [Learner adaptation: blind review results](learner-adaptation-blind-review-results.md).

The next evaluation is specified in:

- [Learner-conditioned benchmark specification v1](learner-conditioned-benchmark-specification.md)
- [Learner-conditioned AI evaluation rubric v1](learner-conditioned-evaluation-rubric.md)

The new design uses three conditions:

- **Stateless:** no learner profile is supplied.
- **Correct Profile:** the target learner's synthetic profile is supplied.
- **Shuffled Profile:** a plausible but mismatched profile from the same topic is supplied.

All responses are evaluated against the target learner profile. The evaluator sees the profile and learning objective but not the generation condition. This is condition-blinded, learner-conditioned evaluation.

The earlier five-dimension review rubric in this document is superseded by the six-dimension rubric in learner-conditioned-evaluation-rubric.md. Do not combine scores from the old and new rubrics as if they were directly comparable.

## Existing runner and data format

The existing example dataset is examples/learner_adaptation_cases.example.jsonl. Each line is one JSON object:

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

## Existing runner usage

Configure at least one model in the local config/providers.json first.

~~~powershell
python scripts/evaluate_learner_adaptation.py examples/learner_adaptation_cases.example.jsonl --model gpt-5-mini --output data/benchmarks/learner-adaptation-results.jsonl --repeats 3
~~~

The --model value must exactly match a model key in local config/providers.json. The evaluator filters the model registry to that single entry for every role; if the model is missing or disabled, the run fails rather than silently selecting another model. Paid models remain disallowed unless --allow-paid is explicitly supplied.

Each JSONL output row contains:

- case ID, condition, replicate, and order within the pair;
- learner state before the question;
- TaskAnalyzer summary and Teacher's derived strategy;
- final answer, completion/error indicators, action trace, evidence count, and timing/validation metrics;
- model name and reasoning effort for TaskAnalyzer, Teacher, and TeachingValidator, plus the model recorded for each Agent action;
- initial confirmed validation-error count, unresolved confirmed-error count after the latest audit, remaining errors after revision, and whether the revision passed independent revalidation.

The output path should remain local and should not be committed if it contains private provider or evaluation information.

## AI-assisted annotation, scoring, and audit

This is an independent personal software project. AI systems may assist with synthetic learner-profile annotation, misconception labeling, expected teaching-behavior drafting, response scoring, technical correctness audits, and result analysis.

Use multiple AI evaluators from different model families where available. Record the exact model identifier when exposed; if a web product does not disclose its underlying model, record the product name and mark the underlying model as unknown. Preserve raw evaluator outputs, normalized scores, prompt versions, timestamps, and audit notes.

AI evaluators are not human students or independent human expert panels. Their errors may be correlated, and their preferences may reflect model-specific writing conventions. Report evaluator disagreement and disclose these limitations. Do not describe AI scores as human ratings or evidence of actual learning gains.

## Interpretation and limitations

- A change in Teacher strategy demonstrates that learner state is consumed by the current teaching pipeline. It does not demonstrate that the strategy is pedagogically optimal.
- The output is stochastic. Repeat runs and report the model, provider, configuration, date, code revision, and any known provider-side changes.
- The existing assessment evaluator relies on lexical/rubric matching. Synthetic profile evidence bypasses the evaluator and seeds the graph directly; it therefore does not validate assessment scoring.
- The paired-output comparison does not measure retention, transfer, time-on-task, or real student learning.
- Synthetic profiles and AI-assisted scoring limit external validity.
- Findings apply only to the tested tasks, profiles, models, prompts, and implementation revision.

Treat findings as exploratory observations and report negative or inconclusive results as well as positive ones. A future real-learner study would require a separate protocol, consent, privacy safeguards, and any applicable institutional review.
