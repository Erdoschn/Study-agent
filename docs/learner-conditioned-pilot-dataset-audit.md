# Pilot benchmark v1: dataset audit

**Dataset:** examples/learner_conditioned_pilot_v1.jsonl  
**Specification:** learner-conditioned benchmark v1  
**Audit type:** Initial AI-assisted structural and conceptual review  
**Status:** Reviewed draft; not yet frozen for generation

## 1. Dataset structure

The dataset contains eight profile-task items:

| Topic | Profiles | Shared task wording |
|---|---:|---|
| Softmax numerical stability | 2 | Yes |
| Conditional vs. joint probability | 2 | Yes |
| Python mutability and references | 2 | Yes |
| SQL JOIN semantics | 2 | Yes |

Each item includes a learning objective, question, known/weak/unknown concepts, misconception(s), expected teaching behaviors, assumptions to avoid, correctness criteria, and source notes.

The pilot generation plan is therefore:

8 profile-task items × 3 conditions × 2 repeats = **48 generated responses**.

For Shuffled Profile, swap the two profiles within each topic. Each response is evaluated against its own target profile, not the supplied mismatched profile.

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

The two profiles distinguish a learner who is weak on the softmax definition/normalization from one who knows the definition but is weak on floating-point overflow. The key misconception in profile A (common shifting changes the distribution) is addressed by requiring a shift-invariance derivation. Profile B requires distinguishing exact mathematical invariance from finite-precision implementation.

**Audit note:** correctness criteria correctly require the maximum shift to bound shifted logits above by zero, so exponentials are at most one. The explanation should not claim this eliminates every possible numerical issue.

### Conditional vs. joint probability

The two profiles distinguish confusion between joint and conditional probability from difficulty identifying the conditioning event in word problems. The criteria include the condition P(B)>0 and distinguish P(A|B) from P(B|A).

**Audit note:** the definitions and intended distinctions are mathematically consistent. Example counts used in generated responses should be checked for denominator consistency.

### Python mutability and references

The two profiles distinguish confusion about mutation versus rebinding from confusion about mutation through function parameters. Both require executable examples and output consistency.

**Audit note:** Python terminology should be kept precise: names are bound to objects; assignment does not automatically copy a list; mutating a shared list is visible through aliases; rebinding a local parameter does not replace the caller's binding. The dataset wording was clarified to state b = a explicitly.

### SQL JOIN semantics

The two profiles distinguish basic LEFT JOIN row preservation from the interaction between outer joins and WHERE predicates. The second profile explicitly guards against the overgeneralization that every WHERE predicate turns a LEFT JOIN into an INNER JOIN.

**Audit note:** the benchmark should use one declared SQL dialect for executable examples. A predicate on a nullable right-side column in WHERE can filter NULL-extended rows, but the exact result depends on the predicate. ON and WHERE predicates must be compared with concrete sample tables.

## 4. Remaining checks before freeze

This audit is an AI-assisted first-pass review, not independent subject-matter expert validation. Before freezing the pilot:

1. Execute all Python snippets and verify their outputs.
2. Execute SQL examples against a declared dialect and verify row sets.
3. Independently recompute all probability examples and softmax algebra if examples are added.
4. Verify technical claims against authoritative references and record the actual sources used.
5. Review whether each profile pair is sufficiently distinct while remaining plausible for the same topic.
6. Freeze the benchmark file hash, rubric version, prompt version, and condition permutation mapping.

The current items specify correctness criteria but do not yet include worked reference answers or executable Python/SQL fixtures. Those should be added as audit artifacts before the pilot responses are generated.

## 5. Interpretation

The current dataset is suitable for the next item-level verification step, not yet for claiming a completed or validated benchmark. Its profiles and expected behaviors are synthetic and AI-assisted. The audit itself is also AI-assisted; it does not remove the need to disclose possible annotation and evaluator bias.
