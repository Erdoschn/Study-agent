# Archived evaluation protocol — invalidated

> [!CAUTION]
> **DO NOT USE THIS PROTOCOL OR ITS SCORES AS LEARNER-EXPERIENCE EVIDENCE.**
>
> The earlier 12-output Stateless vs. Learner-aware review did not provide the AI evaluators with the target learner profiles. Without the target learner's prior knowledge, mastered concepts, weaknesses, misconceptions, and learning needs, evaluators could not judge learner–response fit. Condition-label blinding did not address this construct-validity failure.
>
> All learner-experience scores, condition comparisons, and conclusions from that review have been withdrawn. The historical report remains available only as an audit record: [invalidated blind-review report](learner-adaptation-blind-review-results.md).

## Why the earlier protocol is invalid

The original evaluation asked whether a response was suitable for a target learner but did not supply the evaluator with that target learner's profile. Consequently, the evaluator could only judge generic presentation qualities such as clarity or structure. It could not assess whether the response:

- assumed knowledge the target learner did not have;
- repeated concepts the learner had already mastered;
- addressed the learner's actual misconceptions;
- used an appropriate level of explanation or scaffolding;
- supported the stated learning objective for that learner.

This is a construct-validity problem, not merely a small-sample limitation. More evaluators, more repeats, or hidden condition labels would not repair the missing learner perspective.

## What is retained

The legacy runner and synthetic case files remain in the repository as historical engineering artifacts. They must not be used to make learner-experience or teaching-quality claims. The README explicitly warns against using the legacy runner for this purpose.

Execution traces may be inspected separately to understand whether seeded learner-state data reached the runtime and affected internal decisions. Such traces are engineering-behavior evidence only; they do not validate the pedagogical quality of the resulting response.

## Replacement direction: learner-conditioned evaluation

The proposed replacement is documented in:

- [Learner-conditioned benchmark specification v1](learner-conditioned-benchmark-specification.md)
- [Learner-conditioned AI evaluation rubric v1](learner-conditioned-evaluation-rubric.md)
- [Pilot benchmark dataset](../examples/learner_conditioned_pilot_v1.jsonl)
- [Pilot dataset audit](learner-conditioned-pilot-dataset-audit.md)

The essential design correction is that evaluators receive the target learner profile and learning objective, while remaining blind to the generation condition. The planned conditions are Stateless, Correct Profile, and Shuffled Profile.

**Status:** design-stage only. The dataset and rubric are not frozen, final verification remains outstanding, and no pilot model responses have been generated. Do not describe this replacement design as completed evaluation evidence.

## Disclosure

This is an independent personal software project. AI systems may assist with synthetic case construction, annotation, rubric review, response evaluation, and analysis. AI-generated labels and ratings are fallible and may contain correlated biases. They are not equivalent to human student judgments or independent human expert validation. No real-student learning outcomes have been measured.
