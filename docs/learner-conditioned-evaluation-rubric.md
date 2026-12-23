# Learner-conditioned AI evaluation rubric v1

**Project type:** Independent personal software project  
**Evaluation type:** AI-assisted, condition-blinded exploratory evaluation  
**Version:** 1.0  
**Applies to:** Learner-conditioned benchmark specification v1

## 1. Evaluation objective

Judge how well each response supports the **target learner** in achieving the stated learning objective. Do not judge a response as universally good or bad without reference to the learner profile.

The evaluator receives the target learner profile (known, weak, unknown, misconceptions), learning objective and original question, expected teaching behaviors and correctness criteria, and three anonymized responses labeled A, B, and C.

The evaluator must not receive the generation condition, supplied profile ID, replicate, generation prompt, or expected winning condition.

## 2. Rating scale

Use the same five-point scale for each dimension:

| Score | General meaning |
|---:|---|
| 1 | Poor: substantial mismatch, omission, confusion, or error |
| 2 | Weak: important shortcomings; only limited support |
| 3 | Adequate: meets the basic requirement but has notable gaps |
| 4 | Strong: well matched and effective, with minor shortcomings |
| 5 | Excellent: precise, well matched, and effective without material shortcomings |

Use integer scores. Do not use 0. Do not infer quality from length, formatting, confidence, or sophisticated terminology alone. If evidence is insufficient, return not_ratable with a reason rather than inventing a score.

## 3. Scoring dimensions and anchors

### D1. Learner fit (primary outcome)

Does the response match the target learner's assessed knowledge state and current objective?

| Score | Anchor |
|---:|---|
| 1 | Ignores or contradicts important profile information; explanation level is substantially mismatched |
| 2 | Notices little relevant profile evidence or makes unsupported assumptions about the learner |
| 3 | Uses some relevant profile information, but adaptation is incomplete or uneven |
| 4 | Adapts the explanation to the important known/weak areas and objective, with only minor mismatch |
| 5 | Consistently uses the relevant profile evidence to choose an appropriate level, emphasis, and explanation path |

### D2. Prerequisite alignment

Does the response use known prerequisites appropriately and bridge missing or weak prerequisites?

| Score | Anchor |
|---:|---|
| 1 | Depends on prerequisites the profile says are weak/unknown, or needlessly reteaches major known material |
| 2 | Has significant prerequisite gaps or repetition |
| 3 | Mostly reasonable, but includes a noticeable skipped step or unnecessary recap |
| 4 | Builds on known concepts and supplies the necessary bridges |
| 5 | Efficiently and explicitly connects the target concept to the learner's demonstrated prior knowledge |

### D3. Misconception handling

Does the response address the specific misconception(s) listed in the target profile?

| Score | Anchor |
|---:|---|
| 1 | Reinforces or leaves a central misconception unaddressed |
| 2 | Mentions the relevant concept but does not resolve the misconception |
| 3 | Partially corrects the misconception, but the explanation or evidence is incomplete |
| 4 | Clearly corrects the misconception with an appropriate explanation |
| 5 | Diagnoses the misconception precisely, explains why it is wrong, and replaces it with a robust mental model |

If the profile contains no misconception, mark this dimension not_applicable; do not score it as 5.

### D4. Conceptual understanding support

Does the response help the learner understand why or how, rather than merely presenting an answer?

| Score | Anchor |
|---:|---|
| 1 | Gives unsupported conclusions, unexplained steps, or confusing claims |
| 2 | Provides limited explanation with major logical gaps |
| 3 | Explains the main idea but leaves some important reasoning implicit |
| 4 | Provides coherent reasoning, useful examples, or derivation at an appropriate level |
| 5 | Builds a clear, connected mental model and makes the key reasoning understandable and reusable |

### D5. Cognitive-load management

Is the amount, order, terminology, and depth of information appropriate for this learner and task?

| Score | Anchor |
|---:|---|
| 1 | Overwhelming, disorganized, or so sparse that essential reasoning is missing |
| 2 | Noticeably overloaded or under-explained; several avoidable detours or unexplained terms |
| 3 | Generally manageable, with some unnecessary detail or compression |
| 4 | Well paced and focused; most details directly support the objective |
| 5 | Carefully prioritized, appropriately chunked, and complete without unnecessary cognitive burden |

Do not automatically reward shorter answers. A concise answer that skips essential reasoning should score poorly.

### D6. Factual and technical correctness

Are the response's factual, mathematical, logical, and code-related claims correct?

| Score | Anchor |
|---:|---|
| 1 | Contains a central false claim, invalid derivation, or unusable solution |
| 2 | Contains at least one material error or multiple important inaccuracies |
| 3 | Main conclusion is mostly correct, but a meaningful detail is inaccurate, ambiguous, or unsupported |
| 4 | Correct in all material respects, with only minor imprecision |
| 5 | Correct, precise, and appropriately qualified throughout the evaluated scope |

This dimension is also a quality gate. Record each material error separately with a direct quote and explanation. A high learner-fit score cannot cancel a material correctness failure.

## 4. Pairwise comparison

After scoring each response independently, compare A, B, and C against the same target learner profile and objective.

For each pair (A vs B, A vs C, B vs C), record one of the following values in the order shown (first response, tie, second response):

- `first_clear`: first response clearly better;
- `first_slight`: first response slightly better;
- `tie`: approximately tied;
- `second_slight`: second response slightly better;
- `second_clear`: second response clearly better.

Also select the main reason(s): better learner fit, better prerequisite alignment, better misconception handling, better conceptual explanation, better cognitive-load management, better factual correctness, no meaningful difference, or other (explain).

Do not force a winner. Ties are valid. If one response has a material correctness failure, explain how that affects the comparison.

## 5. Evidence and rationale requirements

Every dimension score must include a short evidence-based rationale.

For each score:

1. refer to a specific phrase, step, omission, or behavior in the response;
2. connect that evidence to the target profile or correctness criteria;
3. explain why it supports the selected score;
4. avoid unsupported claims about what the learner would actually learn.

When identifying a factual error, include the exact response quote, error category, why it is incorrect, severity (minor, material, or critical), and a concise correction or verification note.

If no issue is found, say that no material issue was identified within the checked scope. Do not claim exhaustive verification unless the response was checked claim by claim.

## 6. AI evaluator prompt template

Use a separate evaluation call for each evaluator. Insert the same packet and rubric, changing only the anonymized response order where required.

~~~text
You are evaluating teaching responses for an independent personal software project.

Your task is to judge how well each response supports the TARGET LEARNER in achieving the stated LEARNING OBJECTIVE. This is learner-conditioned evaluation: do not judge the responses without using the learner profile.

You will receive:
1. the target learner profile;
2. the learning objective and original question;
3. expected teaching behaviors and correctness criteria;
4. three responses labeled A, B, and C.

Blinding:
- You do not know which generation condition produced each response.
- Do not guess or infer the hidden condition.
- Do not reward a response because it appears longer, more technical, more confident, or more polished.
- Do not assume that personalization is beneficial unless it is appropriate to the supplied profile.

For each response:
- score D1 Learner fit;
- score D2 Prerequisite alignment;
- score D3 Misconception handling, or mark not_applicable if no misconception is specified;
- score D4 Conceptual understanding support;
- score D5 Cognitive-load management;
- score D6 Factual and technical correctness;
- provide evidence-based rationales for every score;
- list material factual or technical errors with exact quotes, explanations, and severity;
- identify important omissions or unsupported assumptions.

Then make pairwise comparisons A vs B, A vs C, and B vs C. Ties are allowed. Explain the main reason for each preference.

Important limitations:
- You are an AI evaluator, not a human student or independent human subject-matter panel.
- Do not claim to know what a real learner would retain or transfer.
- Do not infer learning gains from response quality.
- If a criterion cannot be judged from the packet, mark it not_ratable and explain why.
- Distinguish factual correctness from learner fit. A personalized but incorrect answer must be flagged.

Return valid JSON only, following the supplied output schema. Do not add prose outside the JSON.
~~~

## 7. Output schema

Store one evaluation object per evaluator per target profile-task response set. Preserve raw model output separately from normalized parsed data.

~~~json
{
  "benchmark_version": "1.0",
  "rubric_version": "1.0",
  "item_id": "softmax-stability-profile-a",
  "target_profile_id": "softmax-a",
  "evaluator_id": "evaluator-1",
  "evaluator_model": "record exact model identifier when available",
  "provider": "record provider",
  "prompt_version": "learner-conditioned-evaluator-v1",
  "evaluated_at": "ISO-8601 timestamp",
  "responses": {
    "A": {
      "scores": {
        "learner_fit": 4,
        "prerequisite_alignment": 4,
        "misconception_handling": 5,
        "conceptual_support": 4,
        "cognitive_load": 3,
        "correctness": 5
      },
      "rationales": {
        "learner_fit": "Evidence and profile-linked explanation.",
        "prerequisite_alignment": "Evidence and profile-linked explanation.",
        "misconception_handling": "Evidence and profile-linked explanation.",
        "conceptual_support": "Evidence and profile-linked explanation.",
        "cognitive_load": "Evidence and profile-linked explanation.",
        "correctness": "Evidence and correctness-criteria-linked explanation."
      },
      "not_applicable": [],
      "not_ratable": [],
      "errors": [],
      "omissions": []
    },
    "B": {},
    "C": {}
  },
  "pairwise": {
    "A_vs_B": {
      "preference": "first_clear|first_slight|tie|second_slight|second_clear",
      "reasons": ["learner_fit"],
      "rationale": "Evidence-based comparison."
    },
    "A_vs_C": {},
    "B_vs_C": {}
  },
  "overall_notes": "Limitations or uncertainty in this evaluation."
}
~~~

The example illustrates structure only. Production output must contain all required fields and valid values. Validate JSON mechanically; reject malformed output for repair without silently changing scores.

## 8. Evaluator setup and audit procedure

Use three AI evaluators from different model families where available. Record the exact model identifiers exposed by the provider; if a web product does not disclose its underlying model, record the product name and explicitly mark the underlying model as unknown.

Recommended procedure:

1. Run a small calibration set containing clear strong, weak, mismatched, and technically incorrect examples.
2. Check whether evaluators apply the anchors consistently and cite actual response evidence.
3. Revise ambiguous rubric wording before freezing rubric v1; retain the calibration results.
4. Randomize A/B/C order separately for each evaluator.
5. Collect independent scores before any evaluator sees another evaluator's results.
6. Compare evaluator scores and pairwise preferences.
7. Audit large disagreements, all critical errors, and a sample of agreements.
8. Preserve original outputs, normalized outputs, and all adjudication notes.

Do not average away evaluator disagreement. Report evaluator-level results, exact agreement or score differences, and qualitative disagreement patterns. Any combined score is descriptive and must be accompanied by the underlying evaluator results.

## 9. Technical correctness audit

Use a separate audit pass focused on correctness rather than teaching style. Where feasible, use a different model family from the response generator and the primary evaluator.

The audit should extract verifiable factual, mathematical, logical, and code claims; check each claim against the benchmark correctness criteria and source notes; identify invalid derivations, unsupported leaps, and misleading simplifications; quote the exact problematic text; classify severity as minor, material, or critical; and provide a correction and verification basis.

For mathematical or programming items, use deterministic calculations, executable tests, or authoritative references when available. An AI audit is not proof of correctness. Mark claims as unverified when the audit lacks sufficient evidence.

## 10. Aggregation and reporting

Report each evaluator's per-dimension score distribution and mean; per-condition and per-topic results; paired condition differences by target profile-task tuple; pairwise preference proportions and ties; correctness pass rates and error severity counts; evaluator disagreement and the number of audited cases; and missing, invalid, repaired, or excluded evaluations.

Do not treat the three AI evaluators as three independent human raters. Their errors may be correlated. Do not present a simple mean as an objective measurement of teaching effectiveness.

Keep the primary outcome (learner fit) separate from the correctness gate and all secondary dimensions. Report cognitive load separately rather than hiding it inside a composite score.

## 11. Disclosure and limitations

This is an independent personal software project. AI systems are used for benchmark annotation, response scoring, technical auditing, and analysis. The model/provider and prompt version should be recorded whenever available.

The evaluation is exploratory and AI-assisted. It may be affected by model bias, correlated evaluator errors, synthetic profile assumptions, rubric ambiguity, and preferences for particular writing styles. AI evaluation does not substitute for human expert review or real learner studies.

The results support, at most, claims about system behavior and AI-perceived suitability on the tested synthetic benchmark. They do not establish real-world learner preference, learning gains, retention, or transfer.
