# Independent review adjudication — learner-conditioned pilot v1

**Status:** Revisions applied; not frozen  
**Reviewers:** DeepSeek 4.1 Flash (Low) and Claude Sonnet 5.6 (Medium)  
**Review basis:** Both reviewers independently received the pre-revision review packet. Their raw outputs are retained unchanged.

## 1. Executive decision

Both reviewers returned **DO NOT FREEZE / PASS WITH REVISIONS**. Their central concern is not a discovered mathematical, Python, or SQL result error. It is whether the benchmark items expose enough information to the generator and whether paired profiles create meaningfully different, observable teaching demands.

The findings justify another revision round. The benchmark remains a draft. No pilot responses have been generated, and no result has been observed.

## 2. Cross-reviewer adjudication

| Finding | Reviewer evidence | Decision | Rationale / action |
|---|---|---|---|
| Source references and verification traceability | DeepSeek VER-01 / VER-02 | Accepted | Keep authoritative source URLs and the dataset audit in the review packet. The audit must distinguish historical evidence from revision smoke tests and final frozen-commit checks. |
| Scored requirements must be visible in the shared task | DeepSeek DESIGN-01; Claude DESIGN-01 | Accepted; material | SQL-B required named fixture reasoning without the fixture being in the question. Customer/order rows are now embedded in the shared question for both SQL profiles. |
| Softmax profiles insufficiently distinct | Claude DESIGN-02; DeepSeek cross-profile discrimination concern | Accepted; material | Softmax-B now targets the distinct finite-precision misconception that max-shifting guarantees strictly positive computed probabilities and prevents underflow. Its behaviors and criteria explicitly test underflow. |
| Softmax-B omitted its main underflow target from criteria | Claude DESIGN-03 | Accepted | Added a criterion for underflow, including logits [0, -1000] and a possible double-precision result [1, 0]. |
| Softmax-A allowed numerical-only evidence while criteria required algebra | Claude DESIGN-04 | Accepted | Algebraic shift-invariance proof is now required; a numerical example is optional. |
| SQL Q3 comment conflated matched and NULL-extended rows | Claude SQL-01; consistent with DeepSeek SQL-01 | Accepted | Corrected the SQL fixture comment and reference explanation: Grace's matched pending row fails the WHERE predicate; Linus's NULL-extended row evaluates to UNKNOWN. |
| Python parameter mutation statement too broad | Claude PY-01 | Accepted | Wording now limits caller-visible mutation to mutation of the passed object before parameter rebinding. |
| Python assignment wording overgeneralized | Claude PY-02 | Accepted | Criteria now distinguish simple name rebinding (name = value) from in-place mutation and do not claim every assignment form is non-mutating. |
| SQL LEFT JOIN preservation wording ambiguous | Claude SQL-02 | Accepted | Clarified that each left-side row appears at least once in the join result before WHERE filtering, and may appear multiple times when it has multiple matches. |
| Softmax notation should identify a vector component | Claude SM-01 | Accepted | Corrected component notation to softmax(z)_i where it appeared in the item criteria. |
| Softmax overflow/underflow explanation should be explicit | Claude SM-02; DeepSeek SOFT-01/02/03 | Accepted | The item now states that finite max-shifted logits produce exponentials no greater than one, while very negative values may underflow. Exact real arithmetic remains distinct from finite-precision computation. |
| Conditional probabilities can sometimes be equal | Claude PROB-01 | Accepted as clarity improvement | Qualify that P(A|B) and P(B|A) are not necessarily different; give an equality example. |
| prerequisites may leak profile identity | Claude DESIGN-05 | Accepted as protocol safeguard; original visibility claim unverified | The benchmark specification now excludes the dataset prerequisites field from generation prompts. It is audit metadata only. Actual prompt traces still need to confirm compliance. |
| Rubric schema IDs and preference enum mismatch | Claude DOC-01 | Accepted | Replaced placeholder profile ID with the dataset's actual softmax-a ID and defined explicit first/tie/second pairwise enum values. |

## 3. Findings not treated as established defects

- Claude could not verify whether the generation harness injects fixture tables or exposes prerequisites. The SQL item is now self-contained, so it no longer depends on undocumented injection. The generation protocol explicitly excludes prerequisites; actual prompt traces must still confirm compliance.
- Claude did not inspect the reference-and-fixtures document or dataset audit because they were not uploaded in its review session. Its comments on those files are not treated as verified findings.
- Neither review establishes that synthetic profiles represent real learner populations or that the benchmark predicts learning gains.

## 4. Technical review status

Both reviewers reported the core probability calculations, Python fixture behavior, and SQL result rows as correct within the checks they performed. DeepSeek previously reported the softmax algebra and numerical example as correct with scope clarifications. Claude independently reported no critical mathematical, Python, or SQL result error.

This is convergent AI-assisted evidence, not human expert validation. Reviewer agreement is not proof. Revised items and fixtures still require deterministic checks against the exact final commit.

## 5. Required checks before freeze

1. Inspect the actual generation prompt payload / runner trace and verify that prerequisites, target-only annotations, expected behaviors, and correctness criteria are not leaked into conditions where they should be hidden.
2. Re-run JSONL schema and paired-question/objective consistency checks.
3. Execute the Python fixture normally and with python -O.
4. Execute all four SQLite queries and compare complete rows and ordering with the reference document.
5. Re-check softmax statements, including finite-input assumptions, exact algebraic identity, no-overflow property of shifted exponentials, and finite-precision underflow example.
6. Validate rubric schema examples and pairwise enum values mechanically.
7. Record exact interpreter/runtime versions, commands, outputs, file hashes, and final commit SHA in the dataset audit.
8. Freeze only after these checks pass; do not generate the 48 pilot responses before then.

## 6. Scope and disclosure

This adjudication was authored by the project developer with AI assistance, based on two AI review outputs and repository artifacts. It is not an independent human adjudication panel. The benchmark remains a synthetic, AI-assisted exploratory evaluation and does not measure real learner learning, retention, or transfer.


## 7. Follow-up implementation after adjudication

The initial audit found no dedicated runner for the three-condition pilot. A separate offline request builder has since been added at `scripts/prepare_learner_conditioned_pilot.py`, with tests at `tests/test_learner_conditioned_pilot_runner.py`. It creates the 48 planned request records, applies the same-topic profile swap, randomizes condition order from a recorded seed, keeps target/supplied profile IDs outside model messages, and hashes each exact message payload. It deliberately excludes prerequisites and evaluator-only annotations from generator messages.

This resolves the missing request-construction layer, but not the full execution audit. The builder does not call a provider; actual model execution, response capture, retries, and effective-parameter verification remain outstanding. The benchmark remains not frozen.
