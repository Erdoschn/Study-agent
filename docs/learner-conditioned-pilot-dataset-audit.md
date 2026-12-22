# Pilot benchmark v1: dataset audit

**Dataset:** examples/learner_conditioned_pilot_v1.jsonl  
**Specification:** learner-conditioned benchmark v1  
**Audit type:** AI-assisted structural, conceptual, and executable-fixture review  
**Status:** Revised draft; prior fixture execution is recorded, but exact environment evidence is incomplete; not frozen for generation

## 1. Dataset structure

The dataset contains eight profile-task items:

| Topic | Profiles | Shared task wording |
|---|---:|---|
| Softmax numerical stability | 2 | Yes |
| Conditional vs. joint probability | 2 | Yes |
| Python mutability and references | 2 | Yes |
| SQL JOIN semantics | 2 | Yes |

Each item includes a learning objective, question, known/weak/unknown concepts, misconception(s), expected teaching behaviors, assumptions to avoid, correctness criteria, and source notes.

The pilot generation plan is 8 profile-task items × 3 conditions × 2 repeats = **48 generated responses**. For Shuffled Profile, swap the two profiles within each topic. Each response is evaluated against its own target learner profile, not the supplied mismatched profile.

## 2. Structural checks

The following checks were performed against the committed JSONL:

- all eight lines parse as JSON;
- all eight item IDs are unique;
- all four topics have exactly two profiles;
- both profiles within each topic use identical question wording;
- required item fields are present;
- learner-profile fields known, weak, unknown, and misconceptions are arrays.

No structural errors were found in the checked version.

## 3. Conceptual review

### Softmax numerical stability

The profiles distinguish a learner weak on the softmax definition/normalization from one who knows the definition but is weak on floating-point overflow. The reference artifact derives common-shift invariance by cancelling the factor exp(-c). Choosing c=max(logits) bounds shifted logits above by zero, so exponentials are at most one.

The reference example uses logits (1000, 1001), whose shifted values are (-1, 0) and whose probabilities are approximately (0.268941, 0.731059). It correctly avoids claiming that max-shifting eliminates all numerical issues; underflow and finite-precision summation remain possible.

### Conditional vs. joint probability

The reference artifact uses a 20-learner count table. Margins are consistent: 6 passed and attended, 4 passed and did not attend, 2 did not pass and attended, and 8 did neither. It obtains P(A∩B)=0.30, P(A|B)=0.75, and P(B|A)=0.60, with P(B)>0. This distinguishes the joint event from the conditional reference population and avoids treating reversed conditionals as interchangeable.

### Python mutability and references

The two profiles distinguish mutation vs. rebinding and mutation through function parameters. The revised executable fixture checks aliasing, in-place append, rebinding, parameter mutation, and local parameter rebinding using explicit exceptions rather than `assert`, so checks are not disabled by `python -O`. The fixture is intended to be run both normally and with optimization enabled.

### SQL JOIN semantics

The two profiles distinguish basic LEFT JOIN row preservation from the interaction between outer joins and WHERE predicates. The shared question and learning objective have been expanded to explicitly include a right-table filter placed in ON versus WHERE, so the SQL-B criterion is no longer an unannounced task requirement. The executable fixture declares SQLite 3-compatible tables and data, then compares INNER JOIN, LEFT JOIN, a right-side predicate in WHERE, and the same predicate in ON. The result sets are consistent with the reference tables. The documentation explicitly avoids the incorrect generalization that every WHERE predicate converts a LEFT JOIN to an INNER JOIN.

## 4. Executable verification performed

The previous audit recorded the following checks against the then-committed fixture logic. The original audit did not preserve the exact command, runtime version, stdout, or artifact hash, so these historical execution claims are not independently reproducible from this record alone:

- **Python 3 assertions: PASS.** Alias mutation and rebinding assertions passed; function-parameter mutation and local-rebinding assertions passed.
- **SQLite execution: PASS.** All four queries executed successfully in an in-memory SQLite database. Returned rows matched the reference artifact:
  - Q1 INNER JOIN: Ada/101/paid; Ada/102/pending; Grace/103/pending.
  - Q2 LEFT JOIN: the Q1 rows plus Linus/NULL/NULL.
  - Q3 WHERE status='paid': Ada/101/paid only.
  - Q4 predicate in ON: Ada/101/paid; Grace/NULL/NULL; Linus/NULL/NULL.

The revised fixture files are [Python](../examples/learner_conditioned_python_fixtures_v1.py) and [SQLite SQL](../examples/learner_conditioned_sqlite_fixtures_v1.sql). Worked explanations, expected outputs, and authoritative references are in [reference answers and fixtures](learner-conditioned-reference-and-fixtures.md).

The softmax algebra and probability arithmetic were checked by direct derivation and count consistency, not by a separately committed automated test. These are arithmetic checks, not external expert review.

## 5. Remaining checks before freeze

1. Verify technical claims against authoritative references and record the actual sources used.
2. Review whether each synthetic profile pair is sufficiently distinct while remaining plausible for the same topic.
3. Review the reference answers and fixtures for clarity and unintended hints that could leak into generated responses.
4. Freeze the benchmark file hash, rubric version, prompt version, and condition permutation mapping.
5. Run a final schema/fixture check from the exact frozen commit before generating responses.

This is an AI-assisted first-pass review, not independent subject-matter expert validation. Fixture execution verifies the specified code and SQL behavior; it does not validate profile realism, prompt efficacy, or evaluator reliability.

## 6. Interpretation

The dataset has passed initial structural checks and the committed Python/SQLite fixtures have executed successfully. It is therefore more technically specified than the initial draft, but it is **not yet a frozen or externally validated benchmark**. Synthetic profiles and AI-assisted review may contain systematic errors and bias. Do not describe these checks as human expert validation or as evidence of real learner outcomes.


## 7. Authoritative references added in revision

The reference artifact now lists exact source titles, sections, URLs, and access date for:
- SciPy `softmax` documentation and the Blanchard–Higham–Higham numerical-analysis paper;
- OpenStax *Introductory Statistics 2e*, Section 3.1;
- Python Tutorial Section 9.1 and the Python Programming FAQ on argument passing;
- SQLite SELECT documentation, including outer-join processing and WHERE filtering.

See [reference answers and fixtures](learner-conditioned-reference-and-fixtures.md). These are documentation checks, not proof that every profile or evaluation criterion is valid.

## 8. Reproducibility evidence still required

The prior audit did not preserve exact interpreter/database versions, full commands, stdout transcripts, or hashes. Those omissions are acknowledged rather than backfilled from memory. The revised fixtures must be executed and their evidence recorded before freeze. In particular, Python checks must pass with and without `-O`; SQL results must be captured from the declared SQLite runtime.
