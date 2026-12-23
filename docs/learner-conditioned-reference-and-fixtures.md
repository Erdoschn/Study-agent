# Learner-conditioned pilot v1: reference answers and executable fixtures

**Purpose:** item-level technical verification for the eight draft profile-task items.  
**Status:** Verification artifact; not independent expert validation.  
**SQL dialect:** SQLite 3. **Python target:** Python 3, standard library only.

## 1. Softmax and numerical stability

For logits \(z=(z_1,\ldots,z_n)\),

\[
\operatorname{softmax}(z)_i=\frac{e^{z_i}}{\sum_{j=1}^{n}e^{z_j}}.
\]

For any finite constant \(c\),

\[
\frac{e^{z_i-c}}{\sum_j e^{z_j-c}}
=\frac{e^{z_i}e^{-c}}{e^{-c}\sum_j e^{z_j}}
=\frac{e^{z_i}}{\sum_j e^{z_j}}.
\]

Over the real numbers, subtracting a common constant preserves the exact mathematical probabilities. This identity assumes a finite, nonempty vector of finite real logits. With \(c=\max_j z_j\), each shifted logit is at most zero and each exponential is at most one. At least one shifted logit equals zero, so at least one exponential equals one and the denominator is at least one. This means the shifted exponentials cannot overflow for finite inputs, since each lies in (0, 1]. It does not eliminate every numerical issue: very small terms may underflow, and floating-point exponentiation and summation can introduce rounding. For example, a standard double-precision softmax calculation on logits (0, -1000) can return (1, 0): the second mathematical probability is positive, but its computed exponential underflows to zero. Thus the algebraic transformation is exact over the reals; a computer implementation is still subject to finite-precision arithmetic.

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

The definition is P(A | B) = P(A ∩ B)/P(B), provided P(B) > 0. The reverse conditional P(B | A) = 0.60 is defined here because P(A)=10/20>0. In general P(A | B) and P(B | A) can be equal in some cases (for example, when P(A)=P(B)>0); they are not necessarily different. Counts sum to 20 and all margins are consistent.

## 3. Python mutability and references

Run [the Python fixture](../examples/learner_conditioned_python_fixtures_v1.py) with Python 3. It uses explicit runtime checks (not `assert`) to verify that:
- b = a binds two names to the same list; it does not copy the list.
- Mutating the shared list through a is visible through b.
- Rebinding a to a new list does not change b's binding.
- Mutating the passed list object through a parameter, before rebinding that parameter, is visible to the caller.
- Rebinding the local parameter with simple assignment does not replace the caller's variable binding. This discussion concerns rebinding a name with `name = value`; it does not imply that every assignment form is non-mutating (for example, slice assignment and some augmented assignments can mutate an object).

The script prints success messages only after all checks pass. Because checks raise `RuntimeError` directly, they remain active when run with `python -O`.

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

The predicate rejects Ada's and Grace's pending matched rows because `pending = 'paid'` is false, and rejects Linus's NULL-extended row because `NULL = 'paid'` evaluates to NULL/UNKNOWN. Grace is removed because her matched pending row fails the filter; she did not receive a NULL-extended row in Q3. Linus is removed because his unmatched row was NULL-extended. This particular predicate removes unmatched left rows; it is not true of every WHERE predicate.

### Q4 — same predicate in ON
| customer_name | order_id | status |
|---|---:|---|
| Ada | 101 | paid |
| Grace | NULL | NULL |
| Linus | NULL | NULL |

The join only matches paid orders, while LEFT JOIN still preserves every left-side customer. Ada has a paid match. Grace's pending order fails the ON condition, so it is not emitted as a matching row; because Grace has no row satisfying the paid-only join condition, LEFT JOIN emits one NULL-extended Grace row. Linus has no order at all, so he also receives a NULL-extended row.

## 5. Verification boundaries

The Python fixture uses explicit checks that remain active under `python -O`. The SQL fixture declares SQLite-compatible schema, data, and four queries; expected outputs are listed above. Record exact runtime versions and execution evidence in the dataset audit before freeze.

These fixtures do not establish that synthetic learner profiles are realistic, that prompts reliably elicit the intended misconceptions, or that AI evaluators are reliable. Those require separate checks. Do not freeze the benchmark until fixture execution and profile-pair review are recorded.


## 6. Authoritative references

The following sources were checked for the claims used in this reference artifact (accessed 2026-12-22):

1. **Softmax:** SciPy documentation, `scipy.special.softmax`, formula and implementation note that shifting is used to avoid overflow: https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.softmax.html
2. **Numerical analysis:** P. Blanchard, D. J. Higham, and N. J. Higham (2021), “Accurately computing the log-sum-exp and softmax functions,” *IMA Journal of Numerical Analysis*, 41(4), DOI: https://doi.org/10.1093/imanum/draa038
3. **Conditional probability:** OpenStax, *Introductory Statistics 2e*, Section 3.1, “Terminology,” including the definition and the condition P(B)>0: https://openstax.org/books/introductory-statistics-2e/pages/3-1-terminology
4. **Python object references and aliasing:** Python Tutorial, Section 9.1, “A Word About Names and Objects”: https://docs.python.org/3/tutorial/classes.html#a-word-about-names-and-objects
5. **Python argument semantics:** Python Programming FAQ, “How do I write a function with output parameters (call by reference)?”: https://docs.python.org/3/faq/programming.html#how-do-i-write-a-function-with-output-parameters-call-by-reference
6. **SQLite joins and filtering:** SQLite SELECT documentation, join processing and WHERE-clause filtering: https://www.sqlite.org/lang_select.html

These references support the stated definitions and language/dialect behavior. They do not independently validate the synthetic learner profiles or the benchmark's measurement validity.
