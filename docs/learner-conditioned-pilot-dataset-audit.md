# Pilot benchmark v1: dataset audit

**Dataset:** examples/learner_conditioned_pilot_v1.jsonl  
**Specification:** learner-conditioned benchmark v1  
**Audit type:** AI-assisted structural, conceptual, and executable-fixture review  
**Status:** Revised draft; revision smoke tests are recorded, but final verification from the frozen commit is outstanding; not frozen for generation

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

1. Review whether each synthetic profile pair is sufficiently distinct while remaining plausible for the same topic.
2. Review the reference answers and fixtures for clarity and unintended hints that could leak into generated responses.
3. Freeze the benchmark file hash, rubric version, prompt version, and condition permutation mapping only after independent review.
4. Run a final schema/fixture check from the exact frozen commit before generating responses.

This is an AI-assisted first-pass review, not independent subject-matter expert validation. Fixture execution verifies the specified code and SQL behavior; it does not validate profile realism, prompt efficacy, or evaluator reliability.

## 6. Interpretation

The dataset has passed initial structural checks. The revised Python and SQLite fixture contents also passed a revision smoke test recorded in Section 9, but that test used temporary working copies rather than a checkout of the eventual frozen commit. The dataset is therefore more technically specified than the initial draft, but it is **not yet a frozen or externally validated benchmark**. Synthetic profiles and AI-assisted review may contain systematic errors and bias. Do not describe these checks as human expert validation or as evidence of real learner outcomes.


## 7. Authoritative references added in revision

The reference artifact now lists exact source titles, sections, URLs, and access date for:
- SciPy `softmax` documentation and the Blanchard–Higham–Higham numerical-analysis paper;
- OpenStax *Introductory Statistics 2e*, Section 3.1;
- Python Tutorial Section 9.1 and the Python Programming FAQ on argument passing;
- SQLite SELECT documentation, including outer-join processing and WHERE filtering.

See [reference answers and fixtures](learner-conditioned-reference-and-fixtures.md). These are documentation checks, not proof that every profile or evaluation criterion is valid.

## 8. Reproducibility evidence still required

The prior audit did not preserve exact interpreter/database versions, full commands, stdout transcripts, or hashes. Those omissions are acknowledged rather than backfilled from memory. The revised fixtures were smoke-tested in a temporary working copy of the committed fixture contents. Python checks passed both normally and with `-O`; the SQL fixture script executed successfully in an in-memory SQLite database and all four result sets matched the expected tables. The exact commands, runtime versions, and outputs are recorded below. A final check and file-hash capture must still be repeated from the exact frozen commit.


## 9. Revision execution record

**Environment**
- Python: 3.13.5
- SQLite runtime linked to Python's `sqlite3` module: 3.46.1
- Database: in-memory SQLite database (`:memory:`)
- Execution location: temporary working copies in the assistant's isolated execution environment; no user machine or production database was accessed.

**Python commands**
```bash
python /tmp/learner_conditioned_python_fixtures_v1.py
python -O /tmp/learner_conditioned_python_fixtures_v1.py
```

Both commands exited with status 0 and printed:
```text
PASS: alias mutation and rebinding.
PASS: function-parameter mutation and local rebinding.
```

**SQLite execution**
The SQL fixture was executed using Python's standard-library `sqlite3` module:
```python
con = sqlite3.connect(":memory:")
con.executescript(sql_fixture_contents)
```
The four SELECT statements were then executed individually to capture their result sets. All matched the reference tables:

- Q1: Ada/101/paid; Ada/102/pending; Grace/103/pending.
- Q2: Q1 rows plus Linus/NULL/NULL.
- Q3: Ada/101/paid only.
- Q4: Ada/101/paid; Grace/NULL/NULL; Linus/NULL/NULL.

**Limitations of this record:** the temporary fixture copies were created from the exact file contents fetched from the target branch during this revision, but the commands were not run from a checkout of the eventual frozen commit. This is a revision smoke test, not the final freeze verification. No claim is made that these checks validate the synthetic profiles or evaluator reliability.


## 10. Independent review revision record (DeepSeek + Claude)

Two independent AI reviews of the pre-revision packet returned DO NOT FREEZE / PASS WITH REVISIONS. Their findings and author adjudication are recorded in [review adjudication](learner-conditioned-review-adjudication-v1.md). The following changes were subsequently committed:

- Softmax profile B now targets finite-precision underflow rather than repeating profile A's shift-invariance misconception. Its expected behaviors and correctness criteria explicitly address underflow; profile A requires the algebraic invariance proof, with a numerical example optional.
- The SQL question now includes the actual customer/order fixture rows for both profiles, so references to Ada, Grace, and Linus are grounded in the task shown to the generator.
- Python criteria now distinguish mutation of the passed object before parameter rebinding and simple name rebinding from other assignment forms.
- SQL wording now distinguishes matched rows filtered by WHERE from NULL-extended rows, and describes LEFT JOIN row preservation as at least once before WHERE filtering.
- The rubric example now uses the dataset profile ID and explicit pairwise preference enum values.
- The benchmark specification excludes the dataset `prerequisites` metadata from generation prompts. The actual generation payload still requires inspection before freeze.
- Softmax reference notes now state that finite max-shifted exponentials cannot overflow, but very negative terms can underflow; the probability reference clarifies that reversed conditional probabilities can sometimes be equal.

**Important:** Sections 2–4 above describe the earlier draft's first-pass review and should not be mistaken for final verification of these post-review edits. The historical smoke tests in Section 9 predate the latest review-driven changes. The exact current branch head is `3069d40669a771253009e8f202bf14fae384c818`. No final Python/SQLite execution, final hash capture, or generation-payload audit has yet been performed against that commit. The benchmark remains **not frozen**; do not generate the 48 pilot responses yet.


**Generation-harness inspection:** The current branch tree contains the benchmark specification, dataset, fixtures, and review documents, but no dedicated learner-conditioned benchmark runner or generation-packet builder. Therefore the `prerequisites` exclusion is currently a written protocol requirement, not a verified runtime guarantee. Before generation, either identify and audit the external/manual prompt assembly procedure or add a minimal reproducible runner that logs the exact payload per condition. Do not claim that profile leakage has been technically ruled out.


## 11. Offline generation request builder

Added `scripts/prepare_learner_conditioned_pilot.py` and tests in `tests/test_learner_conditioned_pilot_runner.py`.

The builder is intentionally offline: it prepares request records and does not call a provider. For each target item, it constructs three conditions:
- `stateless`: no learner profile in the messages;
- `correct_profile`: the target item's learner profile;
- `shuffled_profile`: the paired profile from the same topic.

It keeps target/supplied profile IDs and condition labels in request metadata, not in model messages. The model messages contain only a fixed system prompt, the common learning objective, the common question, and (for the two profile conditions) the four learner-profile fields: known, weak, unknown, and misconceptions. Dataset-only metadata and evaluator annotations are not included.

The request record includes provider/model identifiers, declared generation parameters, replicate, deterministic randomized condition order and seed, runner/prompt versions, repository commit when discoverable, and a SHA-256 hash of the canonical message payload. A sidecar manifest records the dataset and output hashes and the request count.

**Test scope:** unit tests cover the 48-request count, all three conditions, profile assignment, deterministic ordering and hashes, paired-task validation, and exclusion of evaluator-only metadata from messages. A repository-dataset integration test checks the actual eight-item pilot dataset. These tests validate request construction only; they do not validate provider execution or generated answer quality.

**Execution boundary:** no model API calls have been made by this builder. No pilot responses have been generated. Provider execution, response capture, retry linkage, and final runtime parameter verification remain separate work and must be completed before any benchmark analysis.
