# Design decisions

## 1. Start from a new codebase
No earlier prototype code is reused.

## 2. Generated projects are Python only
One language keeps testing and security scanning manageable within the project time.

## 3. Stage order is enforced by the project state
Only the current stage can be approved, so no caller can skip a stage.

## 4. Approved stages can be reopened
Later approved stages are marked for re-approval, so they cannot silently disagree
with a changed earlier decision. This supports traceability.

## 5. The decision log is append-only
Reopening adds an entry and never rewrites history.

## 6. Revision requests are logged
Each request is stored with the rejected proposal. The evaluation plan measures how
often developers revise a proposed output, and the log provides that count.

## 7. Proposals are saved until decided
Restarting shows the same proposal, so no model call is paid for twice.

## 8. Each project is one JSON record in SQLite
State and decision log are saved together in one transaction. This can be split into
separate tables if querying across projects becomes necessary.

## 9. Claude Sonnet 5.5 at medium effort
Chosen by the developer for cost. The model can be changed with `--model`, and must be
kept the same for every participant during the evaluation.

## 10. Safety-filter fallback is enabled
A declined request is retried on another model, so security topics do not stall a
stage. Decide before the evaluation whether to keep it, because it can change which
model answers.

## 11. Revisions include the rejected proposal
The agent edits what the developer saw instead of starting again.

## 12. Testing cannot be approved until the tests pass
The result comes from actually running pytest, not from the model's claim.

## 13. Generated code is limited to the standard library
Installing packages chosen by a model is a supply-chain risk. Revisit this if the
case study needs a web framework.

## 14. Generated code is not sandboxed
Protections: the developer reads and confirms before it runs, file paths are checked,
the API key is removed from its environment, and runs time out. State this limitation
in the report and in participant information.

## 15. The security gate is at the Security and Quality stage
The scan runs before the agent speaks, and the agent only explains it. The model cannot
overrule the result. A file that is not valid Python is a HIGH finding, and a scan that
fails to run counts as not passed. Blocked approvals are logged.

## 16. The gate uses a small, fixed, local rule set
It is offline, repeatable and frozen with the code. It does not find every
vulnerability: for example it cannot judge missing permission checks.

## 17. Score the evaluation with different rules
Framework users pass these rules by construction, so judging both groups with them
would be unfair. Use an independent rule set or a second scanner.

## 18. Traceability is checked by code as well as by the agent
The list shows which requirement numbers appear in the code and tests. A mention is not
proof, so the Validation agent and the developer still judge each requirement.

## 19. Revised code is merged with the previous files
Found in the first real run: the model returned only the files it had changed, and the
rest were lost. Unchanged files are now carried over, which also costs less. A limit is
that a revision cannot delete a file.

## 20. Unapproved tests are kept when the code is reopened
The same tests then check the fix.

## 21. The web API is for one local user
It listens on 127.0.0.1 only and has no login. It rejects other host names and requires
a custom header on every change, so another website open in the same browser cannot
spend API credit or run code. Running tests needs an explicit confirmation.

## 22. The terminal and web interfaces share one orchestrator
The gates are enforced below both, so neither can bypass them.

## 23. Every agent is told that tests use pytest
In the shop trial the Requirements agent asked for unittest, to follow the standard
library rule, and Validation then reported the pytest tests as not meeting it.
