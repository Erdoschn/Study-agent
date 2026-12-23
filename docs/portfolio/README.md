# Study Agent Portfolio Evidence

This directory contains the reviewed screenshot evidence for the Study Agent internship application.

## Evidence files

| ID | Filename | What it demonstrates |
|---|---|---|
| E01 | [E01-evaluation-construct-validity-correction.png](evidence/E01-evaluation-construct-validity-correction.png) | The user reframes the evaluation question: teaching quality must be assessed relative to a learner, their current state, and a learning objective—not as an abstract property of an answer. |
| E02 | [E02-goal-maintenance.png](evidence/E02-goal-maintenance.png) | The user maintains the application goal and redirects priorities toward a deliverable application, rather than allowing optional experiments to become blockers. |
| E03a | [E03a-technical-scope-correction.png](evidence/E03a-technical-scope-correction.png) | The user identifies missing technical substance and requires the project description to include actual Harness Engineering, Prompt Engineering, and Agent-system work. |
| E03b | [E03b-implementation-claim-calibration.png](evidence/E03b-implementation-claim-calibration.png) | The user challenges overgeneralized project claims and requires distinctions between implemented mechanisms, limited evidence, and unproven learning outcomes. |
| E04 | [E04-role-based-prompt-configuration.png](evidence/E04-role-based-prompt-configuration.png) | Role-specific prompt configuration in `config/prompts.json`, including separate responsibilities and output constraints. |
| E05a | [E05a-harness-tool-allowlist.png](evidence/E05a-harness-tool-allowlist.png) | Harness-level tool allow-list and forbidden tool/action boundaries in `ToolExecutor`. |
| E05b | [E05b-harness-registration-and-verification-boundary.png](evidence/E05b-harness-registration-and-verification-boundary.png) | Tool registration checks and evidence-anchored verification input handling. |
| E06 | [E06-agent-execution-loop.png](evidence/E06-agent-execution-loop.png) | The AgentToolLoop execution structure, state updates, and cancellation handling. |
| E07 | [E07-github-evaluation-correction.png](evidence/E07-github-evaluation-correction.png) | The evaluation correction is recorded in the actual GitHub PR, including withdrawal of the invalid comparison and explicit limitations. |
| E08 | [E08-study-agent-demo.png](evidence/E08-study-agent-demo.png) | A screenshot of the running Study Agent prototype and its user-facing interaction. |

## Evidence standards and limitations

- Screenshots are authentic records from the project workflow, source code, and GitHub; they are not reconstructed or fabricated.
- Conversation screenshots show examples of human-in-the-loop direction setting and correction. They do not independently prove the quality of the final software.
- Code screenshots demonstrate selected implementation details, not comprehensive security or production readiness.
- The earlier 12-output learner-experience comparison was invalidated because evaluators were not given the target learner profiles. Its scores and conclusions must not be reused as evaluation evidence.
- The replacement learner-conditioned evaluation remains a design-stage proposal; it is not completed evaluation evidence.
- Study Agent has not yet established improved real-student learning, retention, or transfer.
- The PR remains open and unmerged. CI status is tied to a specific commit; see the PR and Actions run for the current state.

The screenshots are supplementary evidence. The repository implementation, README, tests, and portfolio documents remain the primary sources for technical claims.
