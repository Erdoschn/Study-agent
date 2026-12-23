# Study Agent

**An evidence-aware, learner-aware AI learning agent research prototype.**

Study Agent explores how an AI learning system can move beyond one-shot question answering by combining an autonomous reasoning loop, evidence handling, explicit learner assessment, and teaching adaptation.

The central question is:

> How can an AI agent use evidence about a learner's current knowledge to make its teaching more appropriate, while keeping the limits of that evidence visible?

This repository is an evolving research and engineering prototype. It is not a validated educational intervention or a production-ready learning platform.

## Why this project exists

A conventional chat interaction is not enough to establish what a student understands. Seeing an explanation, asking a question, or answering one easy question should not automatically be treated as proof of mastery.

Study Agent therefore separates two responsibilities:

1. **Reasoning and evidence:** understand the request, decide whether to search, calculate, verify, assess, answer, or stop, and preserve observations across the run.
2. **Learner-aware teaching:** maintain an explicit assessment-based view of learner knowledge and let the Teacher use that state to choose a teaching strategy.

The project is intended to make these decisions inspectable and testable, rather than treating a fluent final answer as evidence that the learning process worked.

## What is implemented

| Area | Current implementation |
|---|---|
| Autonomous agent loop | Task analysis followed by a dynamic Reason → Act → Observe loop. Actions include SEARCH, CALCULATE, VERIFY, ASSESS, ANSWER, and STOP. |
| Search and tools | Search routing with arXiv and Wikipedia providers, a restricted AST calculator, and Harness-controlled tool execution. |
| Evidence handling | Evidence records, relevance and coverage metadata, claim tracking, and verification observations. A harness verification status is not a formal proof of truth. |
| Learner model | A SQLite-persisted Knowledge Graph with concept-level assessment history and learner stages such as new, learning, familiar, mastered, and weak. |
| Formal assessment | Explicit assessment generation, answer evaluation, and learner-state updates. Ordinary conversation alone does not certify mastery. |
| Adaptive teaching | Teacher receives learner state and graph context, derives a teaching strategy, and generates a teaching response. |
| Teaching review | An optional model-based TeachingValidator can request a revision for a detected major error or mark the result uncertain. It is not an independent formal verifier. |
| Model routing | Model selection and reasoning-effort selection are separate from the Reasoner's action decision. Runtime reliability and configured capability metadata inform routing. |
| Interfaces | CLI, an OpenAI-compatible unified HTTP API with streaming, and optional browser-backed model integration. |
| Observability | Metadata-only token usage logging for supported OpenAI-compatible API responses, when the provider supplies usage counters. |

### Current learner-aware behavior

The learner state is passed to TaskAnalyzer and to the Teacher. The Teacher uses known, weak, learning, and misconception signals to select a teaching strategy such as:

- correction-first teaching when misconceptions are recorded;
- scaffolding when weak topics are recorded;
- consolidation when topics are being learned;
- building on existing knowledge when known topics are available;
- a basic introduction when there is no assessed learner context.

This is a rule-based strategy selection layer, not a learned pedagogical policy. The strongest directly testable claim today is that explicit learner state can change the strategy and context supplied to the Teacher. The repository does **not** yet establish that this reliably improves student learning outcomes.

## System overview

~~~mermaid
flowchart TD
    U[User question] --> TA[TaskAnalyzer]
    TA --> LOOP[AgentToolLoop]
    LOOP <--> R[AgentReasoner]
    LOOP --> X[ToolExecutor]
    X --> S[SearchRouter]
    X --> C[Restricted calculator]
    X --> V[Evidence verification]
    LOOP --> A[Assessment action]
    LOOP --> T[Teacher]
    T --> TV[TeachingValidator]
    TV --> OUT[Final response]
    KG[(KnowledgeGraph / SQLite)] --> TA
    KG --> T
    MR[ModelRouter] -. model and effort .-> TA
    MR -. model and effort .-> R
    MR -. model and effort .-> T
    MR -. model and effort .-> TV
    A --> KG
~~~

Responsibilities are intentionally separated:

- **TaskAnalyzer** interprets the initial task and receives the currently available learner summary.
- **AgentReasoner** decides the next action.
- **ToolExecutor** executes approved tools and returns observations.
- **Evidence components** keep retrieval results, relevance, coverage, claims, and verification observations explicit.
- **KnowledgeGraph** stores concepts and explicit assessment evidence.
- **Teacher** uses the learner context to organize an explanation.
- **TeachingValidator** provides a second model review; uncertainty remains possible and must not be presented as proof.

## Run locally

The project requires Python 3.11 or 3.13 for the CI-tested configurations.

1. Create a virtual environment and install dependencies:

   ~~~powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python -m pip install -r requirements-dev.txt
   ~~~

2. Create a local provider configuration and add your own provider credentials:

   ~~~powershell
   Copy-Item config/providers.example.json config/providers.json
   ~~~

   Edit config/providers.json locally. It is excluded from Git. Do not commit API keys or local credentials.

3. Start the CLI:

   ~~~powershell
   python main.py
   ~~~

   Or start the unified API:

   ~~~powershell
   python examples/study_agent_unified_api.py
   ~~~

   The unified API uses a local loopback address by default and exposes the OpenAI-compatible /v1 interface. See the API sections in the source and examples for the exact endpoints and request shape.

## Demonstration and evaluation

See the [portfolio demo runbook](docs/demo-runbook.md) for an evidence-led recording sequence, a bounded live paired-run command, and explicit claim/privacy checks.

### Run a paired learner-state comparison

The repository includes a small exploratory runner comparing two conditions on the same questions:

- **stateless:** an empty learner graph;
- **learner-aware:** a separate graph seeded with explicit synthetic assessment evidence from the case file.

~~~powershell
python scripts/evaluate_learner_adaptation.py examples/learner_adaptation_cases.example.jsonl --model gpt-5-mini --output data/benchmarks/learner-adaptation-results.jsonl
~~~

The required --model argument pins TaskAnalyzer, Agent actions, Teacher, and TeachingValidator to one exact local model entry. The runner records role-level model names and reasoning effort alongside learner state, Teacher strategy, answer, actions, timing, and execution metrics. Use --repeats 3 or more for exploratory repeated runs. Use --allow-paid only when paid-model use is intentional.

This runner is an **output-comparison harness**, not an automatic pedagogical-quality judge. Review the paired outputs with the rubric in [Learner adaptation evaluation](docs/learner-adaptation-evaluation.md). Synthetic profile evidence is test input, not real student data. A small model-output comparison cannot establish causal improvements in learning.

### Prepare the learner-conditioned pilot requests

The separate v1 pilot uses three conditions (Stateless, Correct Profile, Shuffled Profile) and the eight-item dataset in `examples/learner_conditioned_pilot_v1.jsonl`. Prepare its 48 auditable request records without making API calls:

```powershell
python scripts/prepare_learner_conditioned_pilot.py examples/learner_conditioned_pilot_v1.jsonl --provider YOUR_PROVIDER --model EXACT_MODEL_ID --temperature 0.2 --top-p 1.0 --max-output-tokens 1800 --reasoning-effort medium --repeats 2 --seed 20261222 --output data/benchmarks/learner-conditioned-pilot-v1-requests.jsonl
```

This is a **profile-conditioned generation experiment**, not an end-to-end Study Agent evaluation. The builder sends direct prompts to a standalone model; it does not invoke TaskAnalyzer, AgentReasoner, Teacher, KnowledgeGraph, learner-state persistence, or the agent tool loop. It can test whether explicit or mismatched profile context changes model responses and how well AI evaluators judge their fit to the target profile. It cannot establish that the Study Agent runtime uses learner state correctly or improves learning outcomes.

The offline builder records exact message payloads, prompt hashes, profile/condition metadata, declared model parameters, and a sidecar manifest. It does not execute model requests. See [the benchmark specification](docs/learner-conditioned-benchmark-specification.md#offline-generation-request-builder) for the payload boundary and execution limitations.


### Offline module demonstrations

~~~powershell
python examples/module_demos.py
~~~

### Automated tests

~~~powershell
python -m pytest -q
~~~

The GitHub Actions workflow tests Python 3.11 and 3.13 and runs the Coder sandbox security tests as a separate job. Check the latest workflow result before treating a branch as verified.

## Token usage and privacy

Token usage is recorded for supported OpenAI-compatible API calls when the provider returns a structured usage object. Browser-backed model sessions do not expose the same counters and are not assigned invented token values.

From the repository root:

~~~powershell
python scripts/token_usage_report.py
python scripts/token_usage_report.py --json
~~~

The report aggregates the current JSONL log and retained rotated backups. It is cumulative only over the records still retained locally; it is not a lifetime total across ChatGPT, Codex, Claude, browser sessions, or other accounts.

The usage log stores request metadata such as provider, model, timestamp, duration, token counts, cache counters, and—when a request context is present—profile/task identifiers. It does not store prompts, completions, API keys, or raw response bodies. Treat the log as private local data and review it before sharing. Cost estimates are only emitted when model pricing is explicitly configured.

See [Token usage observability](docs/token-usage-observability.md) for configuration and limitations.

## Project structure

~~~text
Study-agent/
├── core/                 # Active Study Agent runtime: agent, reasoner, teacher, learner graph
├── tools/search/         # Search providers and routing
├── integrations/         # HTTP/MCP and provider integrations
├── examples/             # Runnable examples and evaluation fixtures
├── scripts/              # Diagnostics, token report, evaluation runners
├── test/                 # Existing unit/integration tests
├── tests/                # Additional tests and architecture/security tests
├── src/study_agent/      # Incremental modular-architecture migration
├── coder/                # Separate coding-agent subsystem and sandbox
├── web/                  # Browser UI
├── config/               # Tracked defaults and example configuration
└── docs/                 # Architecture, security, and evaluation documentation
~~~

The architecture migration is incremental. The active agent runtime still primarily lives in core/. The src/study_agent/ package contains an initial set of domain, application, port, and infrastructure components; it does not mean the entire runtime has migrated. See [Architecture status](docs/architecture/README.md) and the [migration plan](docs/architecture/migration-plan.md).

## Current limitations

The following limits are important when interpreting the project:

1. **Assessment scoring is heuristic.** AssessmentEvaluator uses normalized text, rubric-token matching, and a limited negation check. It is not a semantic grader and can mishandle valid paraphrases or superficially similar incorrect answers. Learner stages are rule-based estimates, not psychometrically validated mastery scores.
2. **Teaching validation is model-based.** A second model review may catch some major issues, but model agreement is not independent proof. The validator can return UNCERTAIN.
3. **Evidence verification is bounded.** Retrieval relevance, claim matching, and verification statuses are harness-level signals. They do not establish universal factual correctness.
4. **Learning impact has not been established.** The repository has engineering tests and an exploratory paired-output runner, but no completed controlled study with real learners.
5. **The learner model is explicit but limited.** It primarily reflects recorded assessments and concept relations; it is not a complete cognitive or longitudinal learning model.
6. **Architecture migration is incomplete.** The legacy runtime remains active while the modular package and application services are introduced incrementally.
7. **The separate Coder subsystem is not the Study Agent's learning loop.** It has its own harness and sandbox boundary and should be presented as an auxiliary engineering component.

These are active engineering and research questions, not capabilities to claim as solved.

## Internship application brief

A concise, application-oriented summary of the project's implementation, evaluation evidence, limitations, CV-ready bullets, and a 90-second demo outline is available in the [Internship portfolio brief](docs/internship-portfolio-brief.md).

## Selected technical documentation

- [Architecture overview](docs/architecture/README.md)
- [Architecture migration plan](docs/architecture/migration-plan.md)
- [Epistemic integrity design](docs/architecture/epistemic-integrity.md)
- [Epistemic accuracy roadmap](docs/epistemic-accuracy-roadmap.md)
- [Security review and self-evolution roadmap](docs/security-review-self-evolution-roadmap.md)
- [Token usage observability](docs/token-usage-observability.md)
- [AI assistance and evaluation disclosure](docs/ai-assistance-disclosure.md)
- [Learner adaptation evaluation protocol](docs/learner-adaptation-evaluation.md)
- [Learner adaptation blind review results](docs/learner-adaptation-blind-review-results.md)
- [Learner-conditioned benchmark specification](docs/learner-conditioned-benchmark-specification.md)
- [Learner-conditioned AI evaluation rubric](docs/learner-conditioned-evaluation-rubric.md)
- [Pilot benchmark dataset](examples/learner_conditioned_pilot_v1.jsonl)
- [Pilot dataset audit](docs/learner-conditioned-pilot-dataset-audit.md)
- [Independent review pack](docs/learner-conditioned-independent-review-pack-v1.md)
- [Independent review prompts and log template](docs/learner-conditioned-independent-review-prompts-v1.md)

## Project status

Study Agent is a personal research prototype under active development. Its purpose is to explore agent architecture and learner-aware teaching mechanisms through implementation, testing, and reproducible evaluation. It should not be represented as a validated educational product or as evidence of improved student outcomes until suitable studies support those claims.
