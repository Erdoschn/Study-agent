> [!CAUTION]
> **INVALIDATED — DO NOT USE AS EVALUATION EVIDENCE**
>
> This historical report is retained for auditability only. Its learner-experience ratings and all condition-level comparisons are withdrawn and must not be cited, summarized as findings, or used in the portfolio.
>
> **Reason for invalidation:** the AI evaluators were given anonymized answers and condition-blinding information, but were not given the target learner profile (prior knowledge, mastered concepts, weaknesses, misconceptions, and learning needs). They therefore lacked the information required to judge whether an answer was appropriate for the intended learner. Hiding the experimental condition does not solve this construct-validity problem. The ratings measured generic impressions of answer presentation, not learner–response fit.
>
> The previously reported means, dimension scores, evaluator-agreement figures, and interpretations are preserved below solely as a record of what was produced. They are **not valid evidence** for comparing learner-aware and stateless teaching. Do not quote any of those numbers in a CV, README, demo, interview, or application document.
>
> The runtime traces may be re-examined separately as engineering artifacts, but they do not rescue the invalid learner-experience evaluation. A future learner-conditioned evaluation must show evaluators the target learner profile while keeping the generation condition hidden.
>
> **Status:** superseded by the learner-conditioned design in [the benchmark specification](learner-conditioned-benchmark-specification.md). That design is still a proposal/pilot specification, not completed evaluation evidence.

# ARCHIVED — INVALIDATED: learner adaptation blind review results

**Evaluation date:** 2026-12-22  
**Repository branch:** `portfolio/study-agent-readme-evaluation`  
**Generation model:** `gpt-5-mini` (pinned across TaskAnalyzer, Agent actions, Teacher, and TeachingValidator)  
**Dataset:** two synthetic cases × two conditions × three repeats = 12 generated answers

## Executive summary

This experiment provides preliminary evidence that explicit learner-state input changes Study Agent's analysis and teaching strategy. It does **not** show that learner-aware answers receive higher perceived instructional-quality ratings: after unblinding, the Stateless condition scored slightly higher overall (4.28/5) than Learner-aware (4.17/5) across the three AI raters.

The most consistent weakness was cognitive-load management. The result suggests that personalization currently changes the response strategy, but may also add explanation volume or complexity without a demonstrated improvement in perceived learner experience.

These are exploratory ratings of answer text by AI evaluators—not ratings from human students, and not evidence of learning gains, retention, or transfer.

## 1. Experimental design and provenance

The raw JSONL contains 12 records. Inspection confirmed that every record identifies:
- one of the two benchmark cases (`softmax-weak` or `conditional-probability-weak`);
- the condition (`stateless` or `learner_aware`) and replicate (1–3);
- `fixed_model: gpt-5-mini`;
- learner state before the question, TaskAnalyzer output, Teacher strategy, final answer, execution metadata, and TeachingValidator metrics.

The two conditions were:
- **Stateless:** empty learner graph; no known or weak topics supplied.
- **Learner-aware:** synthetic assessment evidence seeded into a fresh learner graph. For Softmax, linear algebra was known and softmax was weak; for Conditional Probability, basic probability was known and conditional probability was weak.

The blind review pack reproduced all 12 answers without editing, removed condition labels and replicate numbers, and shuffled answer order. This was condition-label blinding, not guaranteed full blinding: wording could still suggest the generation condition.

### Unblinded response mapping

| Case | Learner-aware responses | Stateless responses |
|---|---|---|
| Softmax and numerical stability | R01, R05, R09 | R04, R06, R10 |
| Conditional vs. joint probability | R02, R07, R11 | R03, R08, R12 |

The mapping was recovered by matching each blind response against the original JSONL answer text and checking the recorded condition and replicate fields—not by judging writing style.

## 2. Evaluation protocol

Three AI evaluators independently rated the 12 answers:
- GPT-6
- DeepSeek web version (the model identity shown by the web product was not independently exposed in the evaluation record)
- Claude Sonnet 5.5 Medium

The final learner-experience rubric used four dimensions, each scored 1–5:
1. Clarity
2. Structure
3. Understanding support
4. Cognitive load (5 means the information load is well managed)

Technical correctness was treated as a separate review concern, not included in this four-dimension learner-experience mean. These scores should therefore not be described as a correctness score.

## 3. Results

### 3.1 Overall evaluator scores

| Evaluator | Overall mean | Softmax mean | Conditional probability mean |
|---|---:|---:|---:|
| GPT-6 | 4.06 | 4.17 | 3.96 |
| DeepSeek web | 4.79 | 4.75 | 4.83 |
| Claude Sonnet 5.5 Medium | 3.81 | 3.75 | 3.88 |
| **Mean across evaluators** | **4.22** | **4.22** | **4.22** |

Evaluator severity differed substantially. DeepSeek was the most lenient and Claude the strictest. The cross-evaluator mean is a descriptive summary, not a calibrated absolute quality score.

### 3.2 Dimension means

| Dimension | GPT-6 | DeepSeek | Claude | Mean |
|---|---:|---:|---:|---:|
| Clarity | 4.00 | 4.83 | 4.17 | 4.33 |
| Structure | 4.50 | 5.00 | 4.00 | 4.50 |
| Understanding support | 4.33 | 5.00 | 4.00 | 4.44 |
| Cognitive load | 3.42 | 4.33 | 3.08 | **3.61** |

Cognitive load was the lowest-rated dimension for all three evaluators. This aligns with the qualitative comments: several answers introduced extensions beyond the immediate question (for example, log-sum-exp, Bayes' theorem, or continuous conditional densities), making some explanations feel longer or more advanced than necessary.

### 3.3 Condition comparison after unblinding

Means below are averages of the three evaluators' per-response means. They are descriptive comparisons over six answers per condition, not inferential statistics.

| Case | Learner-aware | Stateless | Difference (Learner-aware − Stateless) |
|---|---:|---:|---:|
| Softmax | 4.11 | 4.36 | −0.25 |
| Conditional probability | 4.22 | 4.20 | +0.02 |
| **Overall** | **4.17** | **4.28** | **−0.11** |

Evaluator-specific overall condition means show the same direction, although the size of the difference varies:

| Evaluator | Learner-aware | Stateless |
|---|---:|---:|
| GPT-6 | 4.04 | 4.08 |
| DeepSeek web | 4.71 | 4.88 |
| Claude Sonnet 5.5 Medium | 3.75 | 3.88 |

The small overall difference should not be interpreted as proof that Stateless is better. The sample is small, the cases are synthetic, and the evaluators are AI systems rather than target learners.

### 3.4 Inter-evaluator disagreement

Across the 48 paired dimension ratings (12 answers × 4 dimensions):
- GPT-6 vs. DeepSeek: 31.25% exact agreement; mean absolute difference (MAE) 0.73.
- GPT-6 vs. Claude: 62.50% exact agreement; MAE 0.38.
- DeepSeek vs. Claude: 16.67% exact agreement; MAE 0.98.

These are descriptive agreement summaries only. They are not a formal inter-rater reliability analysis, and no reliability coefficient is claimed.

## 4. Interpretation

### What the experiment supports

1. **The learner-state mechanism is active.** The raw records show the expected state distinction: the Learner-aware condition receives the synthetic known/weak-topic evidence, while the Stateless condition starts with an empty learner state.
2. **The state changes the teaching strategy.** In these cases, Learner-aware runs selected scaffolded teaching, while Stateless runs selected basic guidance. Task analysis also incorporated learner context in the Learner-aware condition.
3. **The current quality evidence is inconclusive and does not favor Learner-aware.** The three-rater mean is slightly lower for Learner-aware overall, with the difference concentrated in the Softmax case. Conditional Probability is effectively tied.

### What the experiment does not support

- It does not establish that learner-aware teaching improves student learning.
- It does not establish retention, transfer, engagement, or time-on-task benefits.
- It does not establish generalization beyond these two synthetic cases.
- It does not isolate the contribution of individual learner-state fields such as `known_topics` and `weak_topics`.
- It does not compare Study Agent against an external tutor or a general-purpose LLM baseline.
- AI evaluator agreement does not substitute for human learner evaluation.

## 5. Engineering observations to carry forward

The raw run records should be retained as the source of truth. In particular, do not reduce validation to the top-level `teaching_validation_status`: at least one record reports `PASS` while also recording a non-zero confirmed-error count. This needs a targeted audit of the validator's status/metric semantics before using validator pass rates as evidence.

The experiment also shows that all 12 records completed, but that fact alone does not imply answer quality or pedagogical success.

## 6. Next steps, prioritized for credible internship evidence

1. **Audit TeachingValidator consistency first.** Trace the raw finding, evidence anchor, confirmed-error count, and final status for any record where these fields disagree. Add regression tests and make the status semantics internally consistent. Do not present the current validator metrics as validated quality evidence.
2. **Run learner-model ablations with the generation model held fixed at `gpt-5-mini`:**
   - full learner-aware condition;
   - remove `known_topics`;
   - remove `weak_topics`;
   - disable adaptive strategy selection.
   
   Keep the same cases, prompts, model, run metadata, and repeated-run discipline. Save raw JSONL and blind the answer labels before review.
3. **Add independent technical-correctness review** for the answers, separate from learner-experience ratings.
4. **Only after the ablation results are stable, consider model comparison.** Do not mix model changes into the learner-state ablation.

For an internship application, the defensible claim at this stage is: *“I implemented a model-pinned paired evaluation showing that explicit learner-state evidence changes the agent's teaching strategy; a blinded AI review did not yet demonstrate a corresponding quality gain, which motivated targeted ablations and validator audits.”*

## 7. Reproducibility and artifact handling

- Evaluation protocol and runner: [Learner adaptation evaluation](learner-adaptation-evaluation.md).
- Raw 12-row JSONL and blind review/rating files are retained separately as local working artifacts; they are not committed here because the raw records contain full generated responses and detailed run metadata.
- Record the exact code revision, provider configuration (excluding secrets), model key, run date, rubric version, and evaluator version with any subsequent rerun.
