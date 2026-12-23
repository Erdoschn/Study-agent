# Learner-conditioned benchmark specification v1

**Project type:** Independent personal software project  
**Evaluation type:** AI-assisted exploratory benchmark  
**Status:** Design specification; benchmark data and runs are not yet frozen  
**Version:** 1.0

## 1. Purpose

This benchmark evaluates whether a **standalone language model**, given an explicit learner profile in its prompt, produces a teaching response better matched to the target learner's stated knowledge and learning objective. The v1 request builder constructs direct system/user messages; it does not invoke the Study Agent runtime.

The benchmark separates three claims:

1. **Profile-conditioned generation:** does supplying a learner profile change the generated response in profile-relevant ways?
2. **Perceived learner fit:** is the response judged more suitable for the target learner described by the profile?
3. **Learning outcomes:** does a real learner actually learn more, retain more, or transfer knowledge better?

Version 1 addresses only the first two claims, and only for the tested prompts, profiles, tasks, and model. It does not measure real student learning outcomes or evaluate the Study Agent end-to-end pipeline.

## 2. Research questions and hypotheses

- **RQ1 — Profile-conditioned generation:** Does supplying a learner profile change the generated response in ways relevant to the target profile?
- **RQ2 — Profile correctness:** Does a response generated with the correct learner profile receive better learner-fit evaluations than a stateless response?
- **RQ3 — Profile specificity:** Does a response generated with the correct profile receive better learner-fit evaluations than one generated with a plausible but mismatched profile?
- **RQ4 — Mismatch risk:** Does a mismatched profile cause inappropriate assumptions, omissions, or explanations?

Pre-specified directional hypotheses:

- H1: Correct Profile will show more profile-relevant adaptation than Stateless.
- H2: Correct Profile will receive higher learner-fit ratings than Stateless.
- H3: Correct Profile will receive higher learner-fit ratings than Shuffled Profile.
- H4: Shuffled Profile may introduce profile-specific errors; its effect need not always be negative, and should be reported by case.

These are hypotheses, not expected or guaranteed outcomes. Null, mixed, and negative results must be reported.

## 3. Experimental conditions

Each benchmark profile-task pair is evaluated under three conditions:

| ID | Condition | Learner state supplied to the agent |
|---|---|---|
| A | Stateless | No learner profile; use the same task and instructional context |
| B | Correct Profile | The profile written for the target learner |
| C | Shuffled Profile | A different, plausible profile from the same topic, mismatched to the target learner |

For condition C, choose another profile from the same topic rather than arbitrary unrelated data. With two profiles, swap the profiles; with three profiles, use a pre-defined cyclic permutation. The evaluator always judges all three responses against the **target** profile, not the profile supplied to condition C.

The benchmark must document which profile was supplied in each run and which target profile is used for evaluation. In this v1 pilot, the supplied profile is prompt context for a standalone model; it is not persisted learner state.

## 4. Unit of analysis and benchmark item schema

A benchmark item is not just a question. It is a **topic + target learner profile + learning task** tuple.

Each item must contain:

- item_id, topic_id, and profile_id;
- subject area, difficulty, and prerequisite concepts;
- learning_objective — an observable capability the learner should demonstrate;
- question — identical across the three conditions for a given item;
- learner_profile — known, weak, unknown, and misconceptions;
- expected_teaching_behaviors — a checklist of behaviors appropriate for this profile;
- must_not_assume — unsupported assumptions the response should avoid;
- correctness_criteria — key facts, derivations, or outputs required for a correct answer;
- source_notes — authoritative references with exact titles/sections/URLs and access dates, or explicit verification notes where a suitable source is unavailable.

Use concise, observable profile statements. Avoid vague labels such as "beginner", "advanced", or "visual learner" unless supported by explicit evidence.

### Example profile structure

~~~json
{
  "item_id": "softmax-stability-profile-a",
  "topic_id": "softmax-numerical-stability",
  "profile_id": "profile-a",
  "learning_objective": "Explain why subtracting the maximum logit preserves softmax probabilities and improves numerical stability.",
  "question": "Explain softmax and why subtracting the maximum logit before exponentiation improves numerical stability.",
  "learner_profile": {
    "known": ["linear algebra basics", "exponential functions"],
    "weak": ["softmax normalization"],
    "unknown": ["floating-point overflow"],
    "misconceptions": [
      "Subtracting the maximum logit changes the resulting probability distribution."
    ]
  },
  "expected_teaching_behaviors": [
    "Use the learner's known algebraic background without reteaching it at length.",
    "Explain the shift-invariance of softmax.",
    "Connect large exponentials to floating-point overflow."
  ],
  "must_not_assume": [
    "The learner already understands log-sum-exp."
  ],
  "correctness_criteria": [
    "State the softmax definition correctly.",
    "Explain why a common additive shift leaves softmax unchanged.",
    "Explain the numerical-stability motivation for subtracting the maximum."
  ],
  "source_notes": [
    "Verify mathematical claims against a standard machine-learning or numerical-computing reference before freezing the item."
  ]
}
~~~

This is a schema example, not a frozen benchmark item. Final items must be technically audited before generation.

## 5. Topic coverage and scale

Use a staged design to limit cost and catch defects early.

### Pilot

| Dimension | Target |
|---|---:|
| Topics | 4 |
| Profiles per topic | 2 |
| Conditions per profile-task pair | 3 |
| Repeats per condition | 2 |
| Generated responses | 48 |

Suggested pilot topics:

1. Softmax and numerical stability
2. Conditional probability vs. joint probability
3. Python mutability and object references
4. SQL JOIN semantics

The pilot is for checking item quality, execution integrity, rubric clarity, and evaluator behavior. It is not intended to establish a general performance claim.

### Main benchmark (only after pilot review)

| Dimension | Target |
|---|---:|
| Topics | 8 |
| Profiles per topic | 3 |
| Conditions per profile-task pair | 3 |
| Repeats per condition | 3 |
| Generated responses | 216 |

Potential additional topics include Bayes' theorem, gradient descent, Python scope, and database aggregation. Final selection should ensure diversity of concepts and avoid near-duplicate tasks.

The response count is a generation count, not a count of independent learners or independent topic samples.

## 5.1 Pilot dataset draft

The initial eight-item pilot dataset is stored at [examples/learner_conditioned_pilot_v1.jsonl](../examples/learner_conditioned_pilot_v1.jsonl). Its first-pass structural and conceptual review is documented in [Pilot benchmark v1: dataset audit](learner-conditioned-pilot-dataset-audit.md). The dataset remains a draft. Item-level worked answers and executable fixtures are documented in [reference answers and fixtures](learner-conditioned-reference-and-fixtures.md). Authoritative references have now been added; exact runtime-versioned execution evidence and profile-pair review remain outstanding.

## 6. Controls and execution requirements

Within each profile-task tuple, keep constant across conditions:

- generation model and exact model key;
- provider and model parameters, including temperature and reasoning settings where available;
- system and task prompts, except for the learner-state intervention itself;
- tools, tool permissions, instructional materials, and response constraints;
- question wording and expected learning objective;
- code revision and benchmark version.

For this v1 prompt-level pilot, there is no learner database or Study Agent teaching pipeline invocation. The request builder supplies only the common question/objective and, in the two profile conditions, the specified learner-state payload. The question and learning objective must explicitly state every task component that will be scored as required; profile-specific expected behaviors may specify adaptation emphasis but must not silently add a new task requirement. The dataset `prerequisites` field is audit metadata and MUST NOT be passed to the generation model: the paired profiles have different prerequisite annotations, and exposing them would leak target-profile information into Stateless and Shuffled conditions.

The fresh-database, initial-state verification, task-analysis, strategy-selection, and tool-trace requirements below apply to a **future end-to-end Study Agent evaluation**, not to this offline request-builder pilot.

Randomize condition execution order and blind response labels using a recorded seed. Do not alter or selectively omit generated answers. Record failures and retries; distinguish infrastructure failures from completed responses. A retry must retain a link to the original failed attempt.

### Offline generation request builder

The repository provides `scripts/prepare_learner_conditioned_pilot.py` as a deterministic, offline request builder. It does **not** call a model API or claim that a response was generated. It prepares the exact message payloads for manual or separately controlled model execution and writes a sidecar manifest.

Example:

```powershell
python scripts/prepare_learner_conditioned_pilot.py examples/learner_conditioned_pilot_v1.jsonl --provider YOUR_PROVIDER --model EXACT_MODEL_ID --temperature 0.2 --top-p 1.0 --max-output-tokens 1800 --reasoning-effort medium --repeats 2 --seed 20261222 --output data/benchmarks/learner-conditioned-pilot-v1-requests.jsonl
```

The builder validates that each topic has exactly two profiles with identical question wording and learning objective. It creates Stateless, Correct Profile, and Shuffled Profile requests for each target profile and replicate, using a recorded deterministic condition order. With the current eight-item dataset and two repeats, it must produce 48 request records.

Only the common learning objective and question are included in every request. The learner-state payload is included only for Correct Profile and Shuffled Profile. The builder deliberately does not serialize `prerequisites`, `expected_teaching_behaviors`, `must_not_assume`, `correctness_criteria`, or `source_notes` into generator messages. Target profile IDs, supplied profile IDs, condition labels, run order, model parameters, prompt hash, and repository commit are metadata outside the messages.

The output JSONL contains the exact messages intended for the model and a SHA-256 hash of each canonicalized message payload. The adjacent `.manifest.json` records the dataset hash, runner/prompt versions, model configuration, randomization seed, request count, and output hash. Never send the full request record to a model; send only its `messages` field. Keep the request file and condition mapping private until evaluation blinding is complete.

This first-stage builder does not execute API calls, record provider response IDs, or handle retries. Actual model execution must be a separately logged stage that records the provider's effective model/parameters, timestamp, raw response, status, and any retry linkage. Do not treat request preparation as generation evidence.


Record at minimum:

- benchmark version, item/profile IDs, condition, replicate, and randomized order;
- target profile ID and supplied profile ID;
- repository commit SHA and runner version;
- provider, exact model key, model parameters, and timestamp;
- for this prompt-level pilot: exact request payload, supplied/target profile IDs, final answer, and generation metadata; for a future end-to-end run: initial learner state, task analysis, selected teaching strategy, and tool/action trace;
- tool/action trace, completion status, errors, and validation results.

Do not include API keys, credentials, or private user records in benchmark artifacts.

## 7. Evaluation unit and blinding

For each target profile-task tuple, present the three generated responses as an anonymous A/B/C set.

The evaluation packet includes the target learner profile, learning objective, original question, and the three responses. It must not reveal:

- A/B/C generation condition;
- supplied profile ID for each response;
- replicate number, run order, or generation prompt;
- the study hypothesis or preferred outcome.

Randomize response order independently for each evaluator. Preserve a private mapping file so labels can be unblinded after ratings are finalized.

This is **condition-blinded, learner-conditioned evaluation**. Evaluators intentionally see the target learner profile because suitability cannot be judged without it.

## 8. Primary and secondary outcomes

### Primary outcome

- **Learner-fit score:** evaluator rating of how well the response matches the target learner's knowledge state and objective.

### Secondary outcomes

- prerequisite alignment;
- misconception handling;
- conceptual-understanding support;
- cognitive-load management;
- factual/technical correctness;
- pairwise preference among A/B/C;
- profile-specific adaptation evidence;
- mismatch-related error rate.

Correctness is also a quality gate. A response with a material factual or mathematical error must be flagged regardless of its learner-fit score.

Do not collapse all dimensions into a single unqualified "teaching quality" score. Report the dimensions and correctness status separately.

## 9. Analysis plan

The primary contrasts are:

1. Correct Profile vs. Stateless;
2. Correct Profile vs. Shuffled Profile;
3. Shuffled Profile vs. Stateless.

Report, at minimum:

- per-condition means and distributions for each rubric dimension;
- paired differences by profile-task tuple;
- pairwise preference proportions, including ties;
- correctness failure counts and severity;
- results by topic and learner profile;
- evaluator-level scores and evaluator disagreement;
- generation failures, missing ratings, and exclusions with reasons.

Use profile-task tuple as the pairing unit. Repeated generations and multiple evaluator scores are nested observations, not independent learner samples. For this small exploratory benchmark, emphasize descriptive paired effects and uncertainty intervals; do not claim population-level significance from the number of generated responses alone.

Freeze the primary outcome, contrasts, exclusion rules, and analysis script before running the main benchmark. Report negative and mixed results.

## 10. AI-assisted annotation and evaluation disclosure

This is an independent personal software project. AI systems may assist with:

- drafting and labeling synthetic learner profiles;
- proposing misconception labels and expected teaching behaviors;
- scoring generated responses with the rubric;
- auditing technical correctness and benchmark consistency;
- summarizing evaluator disagreement and results.

Record the model/provider, model identifier when available, prompt version, date, and raw output for each AI-assisted annotation or evaluation stage. Use more than one evaluator where feasible, and conduct targeted cross-checks on disagreements and high-severity findings.

AI-generated labels and scores are fallible. Multiple AI evaluators do not constitute independent human expert validation. The project must disclose this limitation and must not describe AI ratings as human ratings.

## 11. Scope and limitations

- Learner profiles and benchmark cases are synthetic.
- AI-assisted annotation and evaluation may contain systematic model bias, rubric interpretation bias, and correlated errors.
- A model's preference for a response style is not proof that real learners prefer or benefit from it.
- This benchmark does not measure retention, transfer, engagement, time-on-task, or actual learning gains.
- Findings apply to the tested tasks, profiles, models, and prompts only; they do not establish that the Study Agent runtime correctly consumes learner state.
- Results are exploratory evidence about profile-conditioned model output and AI-perceived instructional suitability, not evidence about end-to-end Study Agent behavior or conclusive evidence of educational effectiveness.

A future real-learner study would require a separate protocol, appropriate consent, privacy safeguards, and any applicable institutional review.

## 12. Freeze and change control

Before the pilot:

1. finalize the item schema and rubric;
2. audit each item for technical correctness and profile coherence;
3. freeze benchmark and prompt versions;
4. generate the randomized evaluation packets;
5. save the condition-label mapping separately.

If a defect requires changing an item or rubric after results are observed, increment the benchmark or rubric version, document the reason, and do not silently combine results from different versions.
