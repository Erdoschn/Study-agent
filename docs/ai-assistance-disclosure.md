# AI assistance and evaluation disclosure

**Project:** Study Agent  
**Project type:** Independent personal software project  
**Disclosure status:** Process summary; not an exhaustive per-token or per-edit audit

## How AI systems were used

AI systems were used as development and research assistants in the following bounded roles:

- **Engineering support:** architecture discussion, implementation planning, code review, debugging hypotheses, test design, and documentation revision.
- **Benchmark preparation:** drafting synthetic learner profiles, identifying possible misconceptions, checking task/profile alignment, and preparing reference answers and executable fixtures.
- **Technical review:** independent AI-assisted review of mathematical, Python, SQL, and benchmark-design claims. Review findings were treated as candidate findings and checked against source material or executable fixtures where possible.
- **Response evaluation:** scoring generated teaching responses against an explicit rubric, comparing evaluator disagreement, and summarizing exploratory results.

AI-generated suggestions were not treated as authoritative by default. Code changes were checked with automated tests where available; technical benchmark claims were checked against cited references and executable fixtures. The repository records the current implementation and known limitations.

## Models and roles recorded for the initial runtime evaluation

| Stage | Recorded model / system | Role |
|---|---|---|
| Response generation | `gpt-5-mini` | Pinned across TaskAnalyzer, Agent actions, Teacher, and TeachingValidator in the 12-output runtime comparison |
| Blind response evaluation | GPT-6 | AI evaluator |
| Blind response evaluation | DeepSeek web product | AI evaluator; underlying model identity was not independently exposed in the evaluation record |
| Blind response evaluation | Claude Sonnet 5.5 Medium | AI evaluator |

Separate technical-review sessions used additional AI systems. Their model/version labels should be reported only where the corresponding review record explicitly identifies them; do not infer hidden backend model identities.

## Human responsibility and limitations

The project owner selected the research direction, approved scope and design decisions, supplied and ran the project environment, and remains responsible for reviewing and accepting changes. AI assistance does not constitute independent human expert validation.

The initial learner-adaptation evaluation used synthetic learner evidence and AI evaluators. It did not involve real students, measure learning gains, or establish retention or transfer. Multiple AI evaluators may share correlated biases and should not be represented as an independent human panel.

AI assistance was used to accelerate implementation and evaluation, not to claim that the system is more effective than human teaching or that its pedagogical decisions are validated.

## Token-usage observability

The repository includes a metadata-only token-usage logger and a local report script. For supported OpenAI-compatible API responses, it records provider/model metadata, timestamps, duration, and provider-returned token counters when available. It does not record prompts, completions, API keys, or raw response bodies.

A token total is meaningful only for the local records still retained and for providers that expose usage counters. It is not a lifetime total across ChatGPT, Codex, Claude, browser sessions, or other accounts. Do not publish a cumulative number without stating its data source, coverage, and collection period.

See [Token usage observability](token-usage-observability.md) for the implementation and local report instructions.
