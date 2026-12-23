# Independent review pack — learner-conditioned pilot v1

**Project:** Study Agent (independent personal software project)  
**Review status:** Draft submitted for independent AI-assisted review; not frozen  
**Benchmark items:** 8 (4 topics × 2 synthetic target profiles)  
**Purpose:** Review the technical reference answers and the validity/coherence of the benchmark items before pilot generation.

## 1. Reviewer instructions

Please review this material independently. Do not assume that the author’s claims are correct. Your job is to find defects, not to validate the work socially.

- Treat the material below as the complete review packet. Do not rely on prior conversations.
- Distinguish confirmed errors from concerns, ambiguities, and optional improvements.
- For every material finding, quote the exact statement or item field, explain the issue, and propose a correction.
- Do not invent authoritative sources or claim to have executed code/SQL unless you actually did.
- If you cannot verify a claim, mark it **unverified** and state what evidence would be needed.
- Do not rewrite the entire benchmark. Prioritize actionable defects.
- The profiles are synthetic scenarios, not claims about real students.
- This is an AI-assisted review of an independent personal project, not human expert validation.

## 2. Technical reference answers under review

### 2.1 Softmax and numerical stability

For a finite, nonempty vector of finite real logits (z=(z_1,\\ldots,z_n)),

\\[
\\operatorname{softmax}(z_i)=\\frac{e^{z_i}}{\\sum_{j=1}^{n}e^{z_j}}.
\\]

For any finite real constant (c),

\\[
\\frac{e^{z_i-c}}{\\sum_j e^{z_j-c}}
=\\frac{e^{z_i}e^{-c}}{e^{-c}\\sum_j e^{z_j}}
=\\frac{e^{z_i}}{\\sum_j e^{z_j}}.
\\]

Over the real numbers, subtracting a common constant preserves the exact mathematical probabilities. With (c=\\max_j z_j), each shifted logit is at most zero; at least one equals zero, so each exponential is at most one and the denominator is at least one. This reduces overflow risk but does not eliminate underflow or floating-point rounding. The algebraic transformation is exact; a computer implementation still uses finite-precision arithmetic.

For logits (1000, 1001), shifting gives (-1, 0), with probabilities approximately (0.268941, 0.731059). Direct double-precision exponentiation of the original large logits overflows, whereas the shifted exponentials are finite.

### 2.2 Conditional vs. joint probability

Let A mean “passed the quiz” and B mean “attended review”. Suppose 20 learners form this table:

| | B: attended | Not B | Total |
|---|---:|---:|---:|
| A: passed | 6 | 4 | 10 |
| Not A | 2 | 8 | 10 |
| Total | 8 | 12 | 20 |

- Joint: P(A ∩ B) = 6/20 = 0.30.
- Conditional: P(A | B) = 6/8 = 0.75; the reference group is the 8 attendees.
- Reverse conditional: P(B | A) = 6/10 = 0.60.

The definition is P(A | B) = P(A ∩ B)/P(B), provided P(B) > 0. The reverse conditional P(B | A) is defined here because P(A)=10/20>0. Counts sum to 20 and all margins are consistent.

### 2.3 Python mutability and references

The intended claims are:
- `b = a` binds two names to the same list; it does not copy the list.
- Mutating the shared list through `a` is visible through `b`.
- Rebinding `a` to a new list does not change `b`'s binding.
- Mutating a list parameter is visible to the caller.
- Rebinding the local parameter does not replace the caller's variable binding.

The executable fixture is `examples/learner_conditioned_python_fixtures_v1.py`. It uses explicit runtime checks rather than `assert`, so checks remain active under `python -O`. Reviewers should inspect it and, if possible, execute it both normally and with optimization enabled.

### 2.4 SQL JOIN semantics (SQLite 3)

Fixture tables contain three customers: Ada, Grace, and Linus. Orders: Ada has paid order 101 and pending order 102; Grace has pending order 103; Linus has no order.

Expected query results:

**Q1 — INNER JOIN**

| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Ada | 102 | pending |
| Grace | 103 | pending |

**Q2 — LEFT JOIN**

| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Ada | 102 | pending |
| Grace | 103 | pending |
| Linus | NULL | NULL |

**Q3 — LEFT JOIN with WHERE status = 'paid'**

| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |

The predicate rejects Ada's and Grace's pending matched rows because `pending = 'paid'` is false, and rejects Linus's NULL-extended row because `NULL = 'paid'` evaluates to NULL/UNKNOWN. Grace is removed because her matched pending row fails the filter; Linus is removed because his unmatched row was NULL-extended. This particular predicate removes unmatched left rows; it is not true of every WHERE predicate.

**Q4 — same predicate in ON**

| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Grace | NULL | NULL |
| Linus | NULL | NULL |

The join only matches paid orders, while LEFT JOIN still preserves every left-side customer. Grace's pending order fails the paid-only ON predicate and is not emitted as a matching row; the LEFT JOIN then emits a NULL-extended Grace row. Linus is NULL-extended because he has no matching order.

The executable SQL fixture is `examples/learner_conditioned_sqlite_fixtures_v1.sql`. Reviewers should inspect and, if possible, execute it using SQLite 3.

## 3. Benchmark design under review

Each topic has two synthetic profiles. Both profiles in a topic receive the same question and learning objective. The Python task explicitly includes both aliasing/rebinding and a function parameter example. The SQL task explicitly includes the customer/order fixture rows in the shared question and asks for both basic INNER/LEFT row preservation and the effect of placing a right-table filter in ON versus WHERE. The three generation conditions are Stateless, Correct Profile, and Shuffled Profile. All generated responses are evaluated against the **target** profile, even when a mismatched profile was supplied to the generator.

### 3.1 Softmax — target profile A

- Known: basic vector notation; exponential functions.
- Weak: normalization into probabilities; softmax computation.
- Unknown: floating-point overflow and finite numeric ranges.
- Misconception: subtracting the maximum logit changes the probability distribution because the input values become different.
- Expected behavior: define softmax and denominator; show common-shift invariance; explain overflow reduction; address misconception.
- Must not assume floating-point representation or log-sum-exp knowledge.

### 3.2 Softmax — target profile B

- Known: softmax maps finite logits to nonnegative values summing to one; denominator normalizes exponentials.
- Weak: floating-point overflow/underflow; why large positive logits can overflow.
- Unknown: log-sum-exp.
- Misconception: after max-shifting, every exponential and probability must remain strictly positive in floating-point computation; underflow to zero cannot occur.
- Expected behavior: avoid lengthy reintroduction; focus on finite precision; distinguish exact mathematical invariance from numerical implementation; explain that shifted exponentials cannot overflow for finite logits but very negative values can underflow to zero.

### 3.3 Conditional probability — target profile A

- Known: probability of a single event; intersection; basic event notation.
- Weak: conditional probability notation and interpretation.
- Unknown: Bayes' theorem; independence tests.
- Misconception: P(A given B) is the same as P(A and B).
- Expected behavior: contrast joint event with the conditional question within B; use a count example and restricted sample space; state formula and P(B)>0; correct misconception.

### 3.4 Conditional probability — target profile B

- Known: joint probability is intersection; conditional formula P(A and B)/P(B); basic fraction arithmetic.
- Weak: choosing the conditioning event in word problems; denominator as restricted population.
- Unknown: Bayes' theorem; conditional independence.
- Misconception: denominator should be P(A) whenever A is mentioned, regardless of which event is given.
- Expected behavior: build on formula; identify event after conditioning bar; contrast P(A|B) and P(B|A).

### 3.5 Python mutability — target profile A

- Known: Python variables can refer to values; lists support append.
- Weak: object identity and aliasing; mutation vs assignment.
- Unknown: copy protocols and deep copying.
- Misconception: assigning a new list to one variable changes the list seen through every other variable that previously referred to the old list.
- Expected behavior: show two names referring to one list; demonstrate in-place mutation; contrast with rebinding; include a short function parameter example showing caller-visible mutation versus local rebinding; trace values; avoid a deep-copy detour.

### 3.6 Python mutability — target profile B

- Known: `b = a` can make two names refer to the same list object; append mutates in place.
- Weak: predicting aliasing behavior across function calls.
- Unknown: mutable default arguments; copy protocols.
- Misconception: appending to a list parameter only changes the local parameter and cannot affect the caller's list.
- Expected behavior: show parameter refers to same mutable object; distinguish mutation from local rebinding; trace caller-visible list.

### 3.7 SQL JOIN — target profile A

- Known: tables contain rows; joins combine rows based on matching conditions.
- Weak: row preservation in LEFT JOIN; NULL values introduced by outer join.
- Unknown: query optimization; relational algebra formalism.
- Misconception: LEFT JOIN removes unmatched left rows like INNER JOIN.
- Expected behavior: use two small tables with an unmatched left row; show both outputs and NULLs; compare a simple right-table filter in ON and WHERE; explain row preservation without requiring detailed three-valued-logic knowledge; correct misconception.

### 3.8 SQL JOIN — target profile B

- Known: LEFT JOIN preserves unmatched left rows and yields NULL for right-side columns; INNER JOIN retains matching rows.
- Weak: interaction between outer joins and WHERE; difference between ON and WHERE.
- Unknown: optimizer transformations; full outer joins.
- Misconception: a WHERE condition on a right-table column after LEFT JOIN never changes which left rows remain.
- Expected behavior: show a right-side WHERE predicate excluding NULL-extended rows; contrast the same filter in ON; explain that Grace's pending order fails the paid-only ON condition and produces a NULL-extended row, while Linus is unmatched; avoid claiming every WHERE predicate converts LEFT JOIN to INNER JOIN.

## 4. Review questions

### Technical correctness
1. Is each mathematical definition, derivation, numerical example, and probability calculation correct?
2. Are claims appropriately qualified? Are any important edge cases missing or misleading?
3. Are the Python claims consistent with Python's object/binding semantics and executable fixture?
4. Are the SQL result tables consistent with the actual SQLite queries and three-valued logic?
5. Are there terminology problems or ambiguous statements that could mislead a learner?

### Profile and benchmark validity
1. Are the profiles internally coherent and plausible as synthetic instructional scenarios?
2. Are the two profiles within each topic meaningfully distinguishable in prior knowledge, weakness, or misconception?
3. Are any profiles over-specified, contradictory, or dependent on knowledge not listed?
4. Do the expected teaching behaviors follow from the profile and learning objective?
5. Do the correctness criteria test the objective without prescribing one preferred wording or teaching style?
6. Could the same response reasonably score well for both profiles, undermining the intended adaptation contrast?
7. Does the shared question remain fair and answerable for both profiles?
8. Are there hidden confounds across topics or profiles that would compromise comparisons?

## 5. Required review output

For each finding, provide:
- ID (e.g. TECH-01 or DESIGN-01);
- severity: **critical / material / minor / suggestion**;
- exact quote or item/field path;
- issue and why it matters;
- proposed correction;
- confidence: high / medium / low;
- verification basis (calculation, execution, documentation, reasoning, or unverified).

Then provide:
1. Executive verdict: **pass / pass with revisions / do not freeze**.
2. Top five changes required before freeze, in priority order.
3. Items/claims you could not verify.
4. Any disagreements with the reference answer or profile assumptions.
5. A short statement of the limits of your own review.

Do not provide only an overall score. Concrete evidence and actionable findings are required.

## 6. Files to inspect alongside this packet

- `docs/learner-conditioned-reference-and-fixtures.md`
- `docs/learner-conditioned-pilot-dataset-audit.md`
- `examples/learner_conditioned_python_fixtures_v1.py`
- `examples/learner_conditioned_sqlite_fixtures_v1.sql`
- `examples/learner_conditioned_pilot_v1.jsonl`
- `docs/learner-conditioned-evaluation-rubric.md`
- `docs/learner-conditioned-benchmark-specification.md`

If a file's contents differ from the summaries in this packet, report the discrepancy rather than silently choosing one. The reference artifact contains authoritative source titles, sections, and URLs; the audit distinguishes the historical execution record from the revision smoke test and lists the final frozen-commit checks still required.
