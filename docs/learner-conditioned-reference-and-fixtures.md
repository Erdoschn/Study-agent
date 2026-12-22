# Learner-conditioned pilot v1: reference answers and executable fixtures

**Purpose:** item-level technical verification for the eight draft profile-task items.  
**Status:** Verification artifact; not independent expert validation.  
**SQL dialect:** SQLite 3. **Python target:** Python 3, standard library only.

## 1. Softmax and numerical stability

For logits \(z=(z_1,\ldots,z_n)\),

\[
\operatorname{softmax}(z_i)=\frac{e^{z_i}}{\sum_{j=1}^{n}e^{z_j}}.
\]

For any finite constant \(c\),

\[
\frac{e^{z_i-c}}{\sum_j e^{z_j-c}}
=\frac{e^{z_i}e^{-c}}{e^{-c}\sum_j e^{z_j}}
=\frac{e^{z_i}}{\sum_j e^{z_j}}.
\]

Subtracting a common constant therefore preserves the exact mathematical probabilities. With \(c=\max_j z_j\), each shifted logit is at most zero and each exponential is at most one, reducing overflow risk. This does not eliminate every numerical issue: very small terms may underflow and summation remains finite-precision.

For logits (1000, 1001), shifting gives (-1, 0), with probabilities approximately (0.268941, 0.731059). Direct double-precision exponentiation of the original large logits overflows, whereas the shifted exponentials are finite.

## 2. Conditional vs. joint probability

Let A mean “passed the quiz” and B mean “attended review”. Suppose 20 learners form this table:

| | B: attended | Not B | Total |
|---|---:|---:|---:|
| A: passed | 6 | 4 | 10 |
| Not A | 2 | 8 | 10 |
| Total | 8 | 12 | 20 |

- Joint: P(A ∩ B) = 6/20 = 0.30.
- Conditional: P(A | B) = 6/8 = 0.75; the reference group is the 8 attendees.
- Reverse conditional: P(B | A) = 6/10 = 0.60.

The definition is P(A | B) = P(A ∩ B)/P(B), provided P(B) > 0. Counts sum to 20 and all margins are consistent.

## 3. Python mutability and references

Run [the Python fixture](../examples/learner_conditioned_python_fixtures_v1.py) with Python 3. It asserts that:
- b = a binds two names to the same list; it does not copy the list.
- Mutating the shared list through a is visible through b.
- Rebinding a to a new list does not change b's binding.
- Mutating a list parameter is visible to the caller.
- Rebinding the local parameter does not replace the caller's variable binding.

The script prints success messages only after all assertions pass.

## 4. SQL JOIN semantics (SQLite 3)

Run [the SQLite fixture](../examples/learner_conditioned_sqlite_fixtures_v1.sql). Sample rows: Ada has paid order 101 and pending order 102; Grace has pending order 103; Linus has no order.

### Q1 — INNER JOIN
| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Ada | 102 | pending |
| Grace | 103 | pending |

Linus is absent because there is no matching order.

### Q2 — LEFT JOIN
| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Ada | 102 | pending |
| Grace | 103 | pending |
| Linus | NULL | NULL |

All left-side customers remain; unmatched right-side columns are NULL.

### Q3 — LEFT JOIN with WHERE status = 'paid'
| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |

The predicate rejects NULL-extended rows (it evaluates to UNKNOWN under SQL three-valued logic) and non-paid matches. This particular predicate removes unmatched left rows; it is not true of every WHERE predicate.

### Q4 — same predicate in ON
| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Grace | NULL | NULL |
| Linus | NULL | NULL |

The join only matches paid orders, while LEFT JOIN still preserves every left-side customer.

## 5. Verification boundaries

The Python fixture uses assertions. The SQL fixture declares SQLite-compatible schema, data, and four queries; expected outputs are listed above. Record actual execution results in the dataset audit before freeze.

These fixtures do not establish that synthetic learner profiles are realistic, that prompts reliably elicit the intended misconceptions, or that AI evaluators are reliable. Those require separate checks. Do not freeze the benchmark until fixture execution and profile-pair review are recorded.
