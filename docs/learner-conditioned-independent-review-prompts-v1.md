# Independent review prompts — learner-conditioned pilot v1

Use these prompts in **separate, fresh conversations** with each reviewer (e.g. Claude and DeepSeek). Do not show one reviewer another reviewer's output until all independent reviews are complete.

## How to use

1. Open a new chat with the reviewer.
2. Attach or paste `docs/learner-conditioned-independent-review-pack-v1.md`.
3. Also attach all seven companion files listed at the end of the pack, especially the raw JSONL, executable fixtures, and dataset audit. The pack is a readable summary; the repository files are the source artifacts.
4. Paste **Prompt A** for the technical review.
5. In a separate fresh chat, repeat with **Prompt B** for the benchmark/profile review.
6. Save the full raw outputs unchanged. Record product name, exact model identifier if disclosed, date, and whether browsing/code execution was actually used.
7. Do not ask the reviewer to reach consensus with the other reviewers.

---

## Prompt A — Independent technical correctness audit

~~~text
You are an independent technical reviewer auditing a draft benchmark reference for an independent personal software project. You have not participated in designing or writing this benchmark.

Your task is to find technical errors, misleading simplifications, missing conditions, and ambiguous claims. Do not try to be agreeable. Do not assume the reference answer is correct.

SCOPE
Review all four topics:
1. Softmax shift invariance and numerical stability.
2. Joint and conditional probability.
3. Python mutability, aliasing, parameter passing, and rebinding.
4. SQL INNER JOIN / LEFT JOIN semantics, including ON versus WHERE in SQLite 3.

REVIEW METHOD
- Check every equation, arithmetic result, table margin, numerical approximation, and logical inference.
- For Softmax, distinguish exact real-number algebra from finite-precision computation. Check the (1000, 1001) example and the stated overflow/underflow limitations.
- For probability, recompute every value and verify the conditioning event and denominator.
- For Python, inspect the actual fixture if provided. Execute it if you have a code tool. Do not claim execution if you did not execute it. Check the language claims against Python semantics.
- For SQL, inspect the actual SQL fixture and execute it with SQLite 3 if available. Compare every result row and ordering with the expected tables. Explicitly check NULL behavior and SQL three-valued logic. Do not generalize that every WHERE predicate after LEFT JOIN removes unmatched rows.
- Identify claims that need authoritative documentation or a clearer dialect/version statement.
- Look for cases where a technically true sentence could still mislead a beginner.

OUTPUT
Return a structured report with:
A. Verdict: PASS / PASS WITH REVISIONS / DO NOT FREEZE.
B. Findings table with ID, severity (critical/material/minor/suggestion), exact quote or file:line/item reference, explanation, proposed correction, confidence, and verification basis.
C. Per-topic verdict and any unchecked claims.
D. Top five required changes, ranked by priority.
E. A concise statement of what you actually executed or externally verified, and what you did not.

SEVERITY
- Critical: invalidates a core result or makes the benchmark materially unsound.
- Material: likely to teach a wrong concept or distort evaluation.
- Minor: imprecision unlikely to change the main conclusion.
- Suggestion: optional clarity or presentation improvement.

CONSTRAINTS
- Never invent a citation, source, execution result, or model identity.
- If you cannot verify something, label it UNVERIFIED.
- Do not rewrite everything. Propose minimal, evidence-based corrections.
- Do not treat another AI's agreement as proof.
- Do not assess real learner learning gains; no real learners were studied.
- This is AI-assisted review, not human expert validation.

Be skeptical, specific, and concise. A verdict of PASS is acceptable only if no critical or material issues remain.
~~~

## Prompt B — Independent benchmark and learner-profile design audit

~~~text
You are an independent reviewer assessing the design validity and internal coherence of a synthetic learner-conditioned benchmark for an independent personal software project. You did not participate in designing it.

Your task is to identify weak, contradictory, unrealistic, confounded, or underspecified benchmark items. Do not assume the profiles are valid merely because they are detailed.

SCOPE
Review all eight topic-profile items in the attached review pack and raw JSONL:
- Softmax A and B
- Conditional probability A and B
- Python mutability A and B
- SQL JOIN A and B

For each topic pair, assess:
1. Whether each profile is internally coherent (known, weak, unknown, misconception).
2. Whether the two profiles are meaningfully distinguishable and would reasonably call for different teaching strategies.
3. Whether each misconception is specific, plausible, and actually testable from the shared question.
4. Whether expected_teaching_behaviors follow from the profile rather than encoding a preferred answer style.
5. Whether correctness_criteria are technically valid, observable, and not overly prescriptive.
6. Whether must_not_assume constraints are useful and non-contradictory.
7. Whether the shared question and learning objective are fair to both profiles.
8. Whether a response could score similarly for both profiles despite the intended distinction, and why.
9. Whether any profile contains hidden prerequisites or unsupported assumptions.

CROSS-ITEM AUDIT
- Compare the difficulty and breadth across topics.
- Identify any topic whose profile contrast is much easier/harder to detect.
- Identify possible evaluator leakage: wording in expected behaviors or criteria that could reveal the intended condition or bias ratings.
- Check whether the benchmark can distinguish correct-profile adaptation from generic high-quality explanation.
- Consider whether the shuffled-profile condition is genuinely plausible and mismatched under the planned profile-swap mapping.

OUTPUT
Return:
A. Verdict: PASS / PASS WITH REVISIONS / DO NOT FREEZE.
B. A table with one row per item (8 rows), columns: item ID, profile coherence, pair distinctiveness, misconception testability, expected-behavior alignment, issue severity, verdict.
C. Findings with exact item_id and JSON field path, severity, rationale, and concrete proposed edit.
D. For each topic pair, state what observable difference a good adapted response should show.
E. Top five required changes before freeze.
F. Any aspects that cannot be validated without real learner data or domain expert input.

CONSTRAINTS
- Treat all profiles as synthetic hypotheses, not empirically validated learner archetypes.
- Do not invent empirical claims about how students learn.
- Do not reward verbosity or a single preferred pedagogy.
- Do not infer actual learning gains from response text.
- Distinguish a flaw in the profile from a flaw in the measurement rubric.
- Do not silently rewrite the items; report proposed changes separately.
- Be explicit about uncertainty and your own limitations.

Be critical and actionable. A PASS verdict is acceptable only if no critical or material design issue remains.
~~~

## Optional Prompt C — Adversarial challenge (use only if A or B surfaces major disagreement)

~~~text
Act as an adversarial reviewer of the attached independent review pack. Do not repeat the prior reviewer's conclusions. Identify the strongest plausible counterargument to each material finding and determine whether it survives that challenge. Also search for important defects the earlier review may have missed.

For each challenged finding, state: finding ID, counterargument, evidence, final disposition (upheld / downgraded / rejected / unresolved), and why. Do not manufacture disagreement. Mark unresolved issues that require executable verification, authoritative documentation, or human domain expertise.

Do not claim that AI reviewers constitute independent human expert validation. Do not infer real learner outcomes.
~~~

## Review log template

| Reviewer | Product / model identifier | Prompt | Date | Tools actually used | Verdict | Critical | Material | Raw output saved at |
|---|---|---|---|---|---|---:|---:|---|
| Reviewer 1 |  | A |  |  |  |  |  |  |
| Reviewer 2 |  | A |  |  |  |  |  |  |
| Reviewer 1 |  | B |  |  |  |  |  |  |
| Reviewer 2 |  | B |  |  |  |  |  |  |

## Aggregation rule

Do not decide by majority vote alone. Resolve findings by evidence:
1. Reproduce arithmetic and executable behavior where possible.
2. Consult authoritative documentation for language/dialect claims.
3. Check whether the issue changes the learning objective, profile distinction, or scoring validity.
4. Record the disposition and rationale for every critical/material finding.
5. If reviewers disagree and evidence cannot resolve the issue, mark it unresolved and do not freeze the affected item.

Keep the original reviewer outputs unchanged. The author’s adjudication should be a separate document; never edit reviewer outputs to make them appear consensual.
